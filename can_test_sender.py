#!/usr/bin/env python3
"""
BCM Car Access 3D — CAN Frame Injector & BCM Telemetry Monitor

Connects to can_bridge.py over WebSocket (ws://127.0.0.1:8765) using only Python 3 stdlib,
lets you inject 0x110 (FOB_CMD_REQ) CAN frames interactively or run an automated demo sequence,
and displays live 0x210 (BCM_STATUS_FB) status frames sent back by car_bmw.html.

Usage:
  python can_test_sender.py               # Interactive CLI
  python can_test_sender.py --demo        # Automated BCM workflow demo over CAN
  python can_test_sender.py --send 110#04 # Send a single CAN frame and exit
"""

import argparse
import asyncio
import base64
import json
import os
import struct
import sys
from typing import Optional

FOB_COMMANDS = {
    0: "FOB_DOOR_LOCK_CMD",
    1: "FOB_DOOR_UNLOCK_CMD",
    2: "FOB_WINDOW_DOWN_CMD",
    3: "FOB_WINDOW_UP_CMD",
    4: "FOB_TRUNK_LOCK_CMD",
    5: "FOB_NO_REQ_CMD",
    6: "FOB_START_CMD",
}


class SimpleWSClient:
    """Minimal RFC 6455 WebSocket client using Python 3 stdlib only."""

    def __init__(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
        self.reader = reader
        self.writer = writer

    @classmethod
    async def connect(cls, host: str, port: int) -> "SimpleWSClient":
        reader, writer = await asyncio.open_connection(host, port)
        key = base64.b64encode(os.urandom(16)).decode("ascii")
        req = (
            f"GET / HTTP/1.1\r\n"
            f"Host: {host}:{port}\r\n"
            f"Upgrade: websocket\r\n"
            f"Connection: Upgrade\r\n"
            f"Sec-WebSocket-Key: {key}\r\n"
            f"Sec-WebSocket-Version: 13\r\n\r\n"
        )
        writer.write(req.encode("ascii"))
        await writer.drain()
        resp = await reader.readuntil(b"\r\n\r\n")
        if b"101" not in resp.split(b"\r\n", 1)[0]:
            raise ConnectionError(f"WebSocket handshake failed: {resp!r}")
        return cls(reader, writer)

    async def send_text(self, text: str) -> None:
        payload = text.encode("utf-8")
        mask = os.urandom(4)
        header = bytearray([0x81])
        n = len(payload)
        if n < 126:
            header.append(0x80 | n)
        elif n < 65536:
            header.append(0x80 | 126)
            header.extend(struct.pack("!H", n))
        else:
            header.append(0x80 | 127)
            header.extend(struct.pack("!Q", n))
        header.extend(mask)
        masked = bytearray(payload[i] ^ mask[i % 4] for i in range(n))
        self.writer.write(header + masked)
        await self.writer.drain()

    async def recv_text(self) -> Optional[str]:
        while True:
            try:
                hdr = await self.reader.readexactly(2)
            except (asyncio.IncompleteReadError, ConnectionError, OSError):
                return None
            opcode = hdr[0] & 0x0F
            length = hdr[1] & 0x7F
            if length == 126:
                length = struct.unpack("!H", await self.reader.readexactly(2))[0]
            elif length == 127:
                length = struct.unpack("!Q", await self.reader.readexactly(8))[0]
            data = await self.reader.readexactly(length)
            if opcode == 0x8:
                return None
            if opcode == 0x1:
                return data.decode("utf-8", errors="replace")

    async def close(self) -> None:
        try:
            self.writer.close()
            await self.writer.wait_closed()
        except Exception:
            pass


def parse_candump_frame(expr: str):
    """Parse '110#0401' or '0x110#04' -> (arb_id, [bytes])."""
    if "#" not in expr:
        raise ValueError("Expected format ID#HEXDATA (e.g. 110#0401)")
    id_str, data_str = expr.split("#", 1)
    arb_id = int(id_str, 16)
    clean = data_str.replace(" ", "").strip()
    if len(clean) % 2 != 0:
        raise ValueError("Hex data length must be even")
    data = [int(clean[i:i + 2], 16) for i in range(0, len(clean), 2)]
    return arb_id, data[:8]


async def run_sender(host: str, port: int, demo: bool, single_send: Optional[str]) -> None:
    ws = await SimpleWSClient.connect(host, port)
    alive = 0
    last_fb_hex = None

    async def send_can(arb_id: int, data: list) -> None:
        hex_str = " ".join(f"{b:02X}" for b in data)
        label = f" ({FOB_COMMANDS[data[0]]})" if arb_id == 0x110 and data and data[0] in FOB_COMMANDS else ""
        print(f"[TX] ID=0x{arb_id:03X} DLC={len(data)} DATA={hex_str}{label}")
        await ws.send_text(json.dumps({
            "type": "can_frame",
            "id": arb_id,
            "dlc": len(data),
            "data": data,
            "source": "can_test_sender",
        }))

    async def send_fob(cmd_idx: int) -> None:
        nonlocal alive
        await send_can(0x110, [cmd_idx & 0xFF, alive & 0x0F])
        alive = (alive + 1) & 0x0F

    async def rx_listener() -> None:
        nonlocal last_fb_hex
        while True:
            raw = await ws.recv_text()
            if raw is None:
                break
            msg = json.loads(raw)
            if msg.get("type") == "hello":
                print(f"[CONNECTED] Bridge interface={msg['interface']}, bitrate={msg['bitrate']} bps")
            elif msg.get("type") == "can_frame":
                arb_id = int(msg["id"])
                data = msg.get("data", [])
                hex_str = " ".join(f"{b:02X}" for b in data)
                if arb_id == 0x210 and len(data) >= 4:
                    # Print 0x210 only when state changes to keep console clean
                    if hex_str != last_fb_hex:
                        last_fb_hex = hex_str
                        f0, f1, win, mot = data[0], data[1], data[2], data[3]
                        mot_name = {0: "STOP", 1: "UP", 2: "DOWN"}.get(mot, str(mot))
                        print(
                            f"[RX 0x210 BCM_STATUS_FB] DATA={hex_str} | "
                            f"lock={f0&1} ign={(f0>>1)&1} mir={(f0>>2)&1} trunk={(f0>>3)&1} "
                            f"blink={(f0>>4)&1} ajar=0x{f1:X} win={win}% ({mot_name})"
                        )
                else:
                    print(f"[RX 0x{arb_id:03X}] DLC={len(data)} DATA={hex_str}")

    rx_task = asyncio.create_task(rx_listener())

    try:
        if single_send:
            arb_id, data = parse_candump_frame(single_send)
            await send_can(arb_id, data)
            await asyncio.sleep(0.3)
            return

        if demo:
            print("\n=== Running Automated BMW X5 BCM CAN Workflow Demo ===")
            await asyncio.sleep(0.5)
            await send_fob(1)  # Unlock
            await asyncio.sleep(1.5)
            await send_fob(2)  # Window Down (hold)
            await asyncio.sleep(1.8)
            await send_fob(5)  # Stop Window (FOB_NO_REQ_CMD)
            await asyncio.sleep(1.2)
            await send_fob(4)  # Open Trunk (realistic 2.5 s power tailgate)
            await asyncio.sleep(3.0)
            await send_fob(4)  # Close Trunk (realistic 2.5 s power close)
            await asyncio.sleep(3.0)
            await send_fob(0)  # Lock + fold mirrors + auto roll-up windows
            await asyncio.sleep(2.5)
            await send_fob(6)  # Remote Start (IGN ON + unfold mirrors)
            await asyncio.sleep(2.0)
            print("=== Demo Complete ===")
            return

        print("\nInteractive CAN Injector ready! Enter:")
        print("  0..6        -> Send 0x110 FOB_CMD_REQ (0=LOCK, 1=UNLOCK, 2=WIN_DOWN, 3=WIN_UP, 4=TRUNK, 5=STOP, 6=START)")
        print("  110#0401    -> Send raw CAN frame (ID#HEXDATA)")
        print("  q           -> Quit\n")
        loop = asyncio.get_running_loop()
        while True:
            line = await loop.run_in_executor(None, sys.stdin.readline)
            if not line:
                break
            cmd = line.strip()
            if not cmd:
                continue
            if cmd.lower() in ("q", "quit", "exit"):
                break
            if cmd.isdigit() and int(cmd) in FOB_COMMANDS:
                await send_fob(int(cmd))
            elif "#" in cmd:
                try:
                    arb_id, data = parse_candump_frame(cmd)
                    await send_can(arb_id, data)
                except ValueError as err:
                    print(f"[ERR] {err}")
            else:
                print("[ERR] Invalid input. Type 0..6, ID#HEXDATA (e.g. 110#0400), or q.")
    finally:
        rx_task.cancel()
        await ws.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="CAN Frame Injector for BCM Car Access 3D")
    parser.add_argument("--host", default="127.0.0.1", help="Bridge WebSocket host (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8765, help="Bridge WebSocket port (default: 8765)")
    parser.add_argument("--demo", action="store_true", help="Run automated CAN BCM workflow demo")
    parser.add_argument("--send", default=None, help="Send single CAN frame (e.g. 110#0400) and exit")
    args = parser.parse_args()

    try:
        asyncio.run(run_sender(args.host, args.port, args.demo, args.send))
    except ConnectionRefusedError:
        print(f"[ERR] Could not connect to ws://{args.host}:{args.port}. Start 'python can_bridge.py' first!")
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
