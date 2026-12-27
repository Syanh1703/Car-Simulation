#!/usr/bin/env python3
"""
BCM Car Access 3D — Local CAN <-> WebSocket Bridge

Bridges standard 11-bit CAN frames between:
  1. WebSocket clients (car_bmw.html 3D simulator, can_test_sender.py, custom scripts)
  2. Either a built-in zero-dependency Virtual CAN bus (default) OR any real/virtual
     CAN interface supported by python-can (pcan, vector, gs_usb, socketcan, slcan, kvaser, virtual).

CAN Matrix (see bcm_car_access.dbc):
  - 0x110 (FOB_CMD_REQ,   DLC 2): Byte 0 = Fob_CmdReqType (0..6), Byte 1 = Alive Counter (0..15)
  - 0x210 (BCM_STATUS_FB, DLC 4): Byte 0 = Flags, Byte 1 = DoorAjar, Byte 2 = WindowPos%, Byte 3 = WindowMotion

Usage:
  # Pure software virtual CAN (no extra packages needed):
  python can_bridge.py

  # Real hardware CAN via python-can (pip install -r requirements.txt):
  python can_bridge.py --interface pcan --channel PCAN_USBBUS1 --bitrate 500000
  python can_bridge.py --interface vector --channel 0 --bitrate 500000
  python can_bridge.py --interface gs_usb --channel 0 --bitrate 500000
  python can_bridge.py --interface socketcan --channel vcan0
"""

import argparse
import asyncio
import base64
import hashlib
import json
import struct
import time
from typing import Dict, Optional, Set

WS_GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"

FOB_ENUM_NAMES = {
    0: "FOB_DOOR_LOCK_CMD",
    1: "FOB_DOOR_UNLOCK_CMD",
    2: "FOB_WINDOW_DOWN_CMD",
    3: "FOB_WINDOW_UP_CMD",
    4: "FOB_TRUNK_LOCK_CMD",
    5: "FOB_NO_REQ_CMD",
    6: "FOB_START_CMD",
}


# ---------------------------------------------------------------------------
# Minimal RFC 6455 Async WebSocket Server (Python 3 stdlib only)
# ---------------------------------------------------------------------------
class WSClient:
    def __init__(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter, peer: str):
        self.reader = reader
        self.writer = writer
        self.peer = peer
        self.closed = False

    async def send_text(self, text: str) -> None:
        if self.closed:
            return
        payload = text.encode("utf-8")
        header = bytearray([0x81])  # FIN + text frame
        n = len(payload)
        if n < 126:
            header.append(n)
        elif n < 65536:
            header.append(126)
            header.extend(struct.pack("!H", n))
        else:
            header.append(127)
            header.extend(struct.pack("!Q", n))
        try:
            self.writer.write(header + payload)
            await self.writer.drain()
        except Exception:
            self.closed = True

    async def send_pong(self, payload: bytes) -> None:
        if self.closed:
            return
        header = bytearray([0x8A, len(payload) & 0x7F])
        try:
            self.writer.write(header + payload)
            await self.writer.drain()
        except Exception:
            self.closed = True

    async def recv_text(self) -> Optional[str]:
        while not self.closed:
            try:
                hdr = await self.reader.readexactly(2)
            except (asyncio.IncompleteReadError, ConnectionError, OSError):
                self.closed = True
                return None

            b0, b1 = hdr[0], hdr[1]
            opcode = b0 & 0x0F
            masked = (b1 & 0x80) != 0
            length = b1 & 0x7F

            if length == 126:
                ext = await self.reader.readexactly(2)
                length = struct.unpack("!H", ext)[0]
            elif length == 127:
                ext = await self.reader.readexactly(8)
                length = struct.unpack("!Q", ext)[0]

            mask_key = await self.reader.readexactly(4) if masked else b""
            data = bytearray(await self.reader.readexactly(length))
            if masked:
                for i in range(length):
                    data[i] ^= mask_key[i % 4]

            if opcode == 0x8:  # Close
                self.closed = True
                return None
            if opcode == 0x9:  # Ping
                await self.send_pong(bytes(data))
                continue
            if opcode == 0xA:  # Pong
                continue
            if opcode == 0x1:  # Text
                return data.decode("utf-8", errors="replace")
        return None

    async def close(self) -> None:
        self.closed = True
        try:
            self.writer.close()
            await self.writer.wait_closed()
        except Exception:
            pass


async def perform_ws_handshake(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> bool:
    try:
        raw = await asyncio.wait_for(reader.readuntil(b"\r\n\r\n"), timeout=5.0)
    except Exception:
        return False

    lines = raw.decode("utf-8", errors="ignore").split("\r\n")
    headers: Dict[str, str] = {}
    for line in lines[1:]:
        if ":" in line:
            k, v = line.split(":", 1)
            headers[k.strip().lower()] = v.strip()

    key = headers.get("sec-websocket-key")
    if not key:
        writer.write(b"HTTP/1.1 400 Bad Request\r\nContent-Length: 0\r\n\r\n")
        await writer.drain()
        return False

    accept = base64.b64encode(hashlib.sha1((key + WS_GUID).encode("ascii")).digest()).decode("ascii")
    resp = (
        "HTTP/1.1 101 Switching Protocols\r\n"
        "Upgrade: websocket\r\n"
        "Connection: Upgrade\r\n"
        f"Sec-WebSocket-Accept: {accept}\r\n\r\n"
    )
    writer.write(resp.encode("ascii"))
    await writer.drain()
    return True


# ---------------------------------------------------------------------------
# CAN Bridge Core
# ---------------------------------------------------------------------------
class CANWebSocketBridge:
    def __init__(self, interface: str, channel: Optional[str], bitrate: int, quiet_feedback: bool):
        self.interface = interface
        self.channel = channel
        self.bitrate = bitrate
        self.quiet_feedback = quiet_feedback
        self.clients: Set[WSClient] = set()
        self.can_bus = None
        self.can_module = None
        self._init_can_bus()

    def _init_can_bus(self) -> None:
        if self.interface == "builtin":
            print(f"[CAN] Running in built-in Virtual CAN bus mode ({self.bitrate} bps, no hardware needed).")
            return

        try:
            import can  # type: ignore
            self.can_module = can
        except ImportError:
            if self.interface == "virtual":
                print("[CAN] python-can not installed; using built-in Virtual CAN bus mode.")
                self.interface = "builtin"
                return
            raise SystemExit(
                f"ERROR: Interface '{self.interface}' requires python-can.\n"
                "Install it with:  pip install -r requirements.txt"
            )

        kwargs = {"interface": self.interface}
        if self.channel is not None:
            kwargs["channel"] = self.channel
        elif self.interface == "virtual":
            kwargs["channel"] = "vcan_bcm"
        if self.interface not in ("virtual", "socketcan"):
            kwargs["bitrate"] = self.bitrate

        self.can_bus = self.can_module.Bus(**kwargs)
        print(f"[CAN] Opened python-can bus: interface={self.interface}, channel={kwargs.get('channel')}, bitrate={self.bitrate}")

    def format_frame_log(self, direction: str, arb_id: int, data: list) -> str:
        hex_data = " ".join(f"{b:02X}" for b in data)
        extra = ""
        if arb_id == 0x110 and len(data) >= 1:
            cmd = FOB_ENUM_NAMES.get(data[0], f"UNKNOWN({data[0]})")
            alive = data[1] & 0x0F if len(data) >= 2 else 0
            extra = f"  [{cmd}, alive={alive}]"
        elif arb_id == 0x210 and len(data) >= 4:
            f0, f1, win, mot = data[0], data[1], data[2], data[3]
            extra = (
                f"  [lock={f0&1} ign={(f0>>1)&1} mir={(f0>>2)&1} trunk={(f0>>3)&1} "
                f"win={win}% mot={mot} ajar=0x{f1:X}]"
            )
        elif arb_id == 0x112 and len(data) >= 1:
            sw_lbl = {0: "OFF", 1: "POS", 2: "LOW", 3: "HIGH"}.get(data[0], str(data[0]))
            flags = data[1] if len(data) >= 2 else 0
            haz = flags & 0x01
            ffog = (flags >> 1) & 0x01
            rfog = (flags >> 2) & 0x01
            turn_part = ""
            if len(data) >= 3:
                t_lbl = {0: "OFF", 1: "LEFT", 2: "RIGHT"}.get(data[2], str(data[2]))
                turn_part = f" Turn={t_lbl}"
            extra = f"  [Switch={sw_lbl} Hazard={haz} FFog={ffog} RFog={rfog}{turn_part}]"
        elif arb_id == 0x113 and len(data) >= 1:
            p_code = data[0] & 0x03
            e_code = (data[0] >> 2) & 0x03
            g_code = (data[0] >> 4) & 0x0F
            p_lbl = {1: "RELEASED", 2: "PRESSED"}.get(p_code, str(p_code))
            e_lbl = {0: "NO_REQ", 1: "REQUEST"}.get(e_code, str(e_code))
            g_lbl = {0: "P", 1: "N", 2: "R", 3: "D"}.get(g_code, str(g_code))
            extra = (
                f"  [VCU_BrakePedalSts=0x{p_code:02X}({p_lbl}) "
                f"EBS_EmerBrakeReq=0x{e_code:02X}({e_lbl}) "
                f"VCU_DriveGearSts=0x{g_code:02X}({g_lbl})]"
            )
        elif arb_id == 0x211 and len(data) >= 1:
            lamp_map = {0: "OFF", 1: "ON", 2: "FAULT"}
            drl_code   = data[0] & 0x03
            pos_code   = (data[0] >> 2) & 0x03
            plt_code   = (data[0] >> 4) & 0x03
            low_code   = (data[0] >> 6) & 0x03
            high_code  = (data[1] & 0x03) if len(data) >= 2 else 0
            brake_code = ((data[1] >> 2) & 0x03) if len(data) >= 2 else 0
            rev_code   = ((data[1] >> 4) & 0x03) if len(data) >= 2 else 0
            buz_code   = ((data[1] >> 6) & 0x03) if len(data) >= 2 else 0
            lturn_code = (data[2] & 0x03) if len(data) >= 3 else 0
            rturn_code = ((data[2] >> 2) & 0x03) if len(data) >= 3 else 0
            ffog_code  = ((data[2] >> 4) & 0x03) if len(data) >= 3 else 0
            rfog_code  = ((data[2] >> 6) & 0x03) if len(data) >= 3 else 0
            wiper_code = (data[3] & 0x03) if len(data) >= 4 else 0
            wash_pump  = ((data[3] >> 2) & 0x01) if len(data) >= 4 else 0
            wash_cut   = ((data[3] >> 3) & 0x01) if len(data) >= 4 else 0
            w_map = {0: "PARK", 1: "LOW30", 2: "HIGH50"}
            extra = (
                f"  [BCM_DaytimeLampSts=0x{drl_code:02X}({lamp_map.get(drl_code, str(drl_code))}) "
                f"BCM_PositionLampSts=0x{pos_code:02X}({lamp_map.get(pos_code, str(pos_code))}) "
                f"BCM_LicensePlateLampSts=0x{plt_code:02X}({lamp_map.get(plt_code, str(plt_code))}) "
                f"BCM_LowBeamLampSts=0x{low_code:02X}({lamp_map.get(low_code, str(low_code))}) "
                f"BCM_HighBeamLampSts=0x{high_code:02X}({lamp_map.get(high_code, str(high_code))}) "
                f"BCM_BrakeLampSts=0x{brake_code:02X}({lamp_map.get(brake_code, str(brake_code))}) "
                f"BCM_ReverseLampSts=0x{rev_code:02X}({lamp_map.get(rev_code, str(rev_code))}) "
                f"BCM_ReverseBuzzerSts=0x{buz_code:02X}({lamp_map.get(buz_code, str(buz_code))}) "
                f"BCM_LeftTurnLampSts=0x{lturn_code:02X}({lamp_map.get(lturn_code, str(lturn_code))}) "
                f"BCM_RightTurnLampSts=0x{rturn_code:02X}({lamp_map.get(rturn_code, str(rturn_code))}) "
                f"BCM_FFogLampSts=0x{ffog_code:02X}({lamp_map.get(ffog_code, str(ffog_code))}) "
                f"BCM_RFogLampSts=0x{rfog_code:02X}({lamp_map.get(rfog_code, str(rfog_code))}) "
                f"Wiper={w_map.get(wiper_code, str(wiper_code))} Wash={wash_pump} Cut10s={wash_cut}]"
            )
        return f"[{direction:6s}] ID=0x{arb_id:03X} DLC={len(data)} DATA={hex_data}{extra}"

    async def broadcast(self, msg_dict: dict, exclude: Optional[WSClient] = None) -> None:
        text = json.dumps(msg_dict)
        dead = []
        for c in list(self.clients):
            if c is exclude:
                continue
            await c.send_text(text)
            if c.closed:
                dead.append(c)
        for c in dead:
            self.clients.discard(c)

    def send_to_hardware_bus(self, arb_id: int, data: list, is_extended: bool = False) -> None:
        if not self.can_bus or not self.can_module:
            return
        try:
            can_msg = self.can_module.Message(
                arbitration_id=arb_id,
                data=bytes(data[:8]),
                is_extended_id=is_extended,
            )
            self.can_bus.send(can_msg)
        except Exception as exc:
            print(f"[CAN TX ERR] {exc}")

    async def handle_ws_client(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        peer = str(writer.get_extra_info("peername"))
        ok = await perform_ws_handshake(reader, writer)
        if not ok:
            writer.close()
            return

        client = WSClient(reader, writer, peer)
        self.clients.add(client)
        print(f"[WS] Client connected: {peer} (active={len(self.clients)})")

        # Send bridge hello metadata
        await client.send_text(json.dumps({
            "type": "hello",
            "interface": self.interface,
            "channel": self.channel or "vcan_bcm",
            "bitrate": self.bitrate,
        }))

        try:
            while True:
                raw = await client.recv_text()
                if raw is None:
                    break
                try:
                    msg = json.loads(raw)
                except json.JSONDecodeError:
                    continue

                if msg.get("type") == "can_frame":
                    arb_id = int(msg["id"], 16) if isinstance(msg["id"], str) else int(msg["id"])
                    data = [int(b) & 0xFF for b in msg.get("data", [])][:8]
                    is_ext = bool(msg.get("extended", False))

                    if not (self.quiet_feedback and arb_id in (0x210, 0x211)):
                        print(self.format_frame_log("WS->BUS", arb_id, data))

                    # Forward to real CAN hardware (if attached)
                    self.send_to_hardware_bus(arb_id, data, is_ext)

                    # Broadcast to all other WebSocket peers (virtual CAN bus fan-out)
                    frame_out = {
                        "type": "can_frame",
                        "id": arb_id,
                        "dlc": len(data),
                        "data": data,
                        "extended": is_ext,
                        "timestamp": round(time.time(), 3),
                        "source": msg.get("source", "ws"),
                    }
                    await self.broadcast(frame_out, exclude=client)
        finally:
            self.clients.discard(client)
            await client.close()
            print(f"[WS] Client disconnected: {peer} (active={len(self.clients)})")

    async def hardware_rx_loop(self) -> None:
        if not self.can_bus:
            return
        loop = asyncio.get_running_loop()
        while True:
            msg = await loop.run_in_executor(None, self.can_bus.recv, 0.1)
            if msg is None:
                await asyncio.sleep(0.005)
                continue
            data = list(msg.data)
            if not (self.quiet_feedback and msg.arbitration_id in (0x210, 0x211)):
                print(self.format_frame_log("BUS->WS", msg.arbitration_id, data))
            await self.broadcast({
                "type": "can_frame",
                "id": msg.arbitration_id,
                "dlc": len(data),
                "data": data,
                "extended": bool(msg.is_extended_id),
                "timestamp": round(msg.timestamp or time.time(), 3),
                "source": self.interface,
            })

    async def run(self, host: str, port: int) -> None:
        server = await asyncio.start_server(self.handle_ws_client, host, port)
        print(f"[WS] CAN WebSocket Bridge listening on ws://{host}:{port}")
        print("[INFO] Open car_bmw.html, select 'CAN (WebSocket)', and click 'Kết nối CAN'.")
        print("[INFO] In another terminal, run 'python can_test_sender.py' to inject CAN frames.")
        rx_task = asyncio.create_task(self.hardware_rx_loop())
        try:
            async with server:
                await server.serve_forever()
        finally:
            rx_task.cancel()
            if self.can_bus:
                self.can_bus.shutdown()


def main() -> None:
    parser = argparse.ArgumentParser(description="BCM Car Access 3D — CAN <-> WebSocket Bridge")
    parser.add_argument(
        "--interface",
        default="virtual",
        help="CAN backend: 'virtual' (default, works with stdlib or python-can), 'builtin', 'pcan', 'vector', 'gs_usb', 'socketcan', 'slcan', 'kvaser'",
    )
    parser.add_argument("--channel", default=None, help="CAN channel (e.g. PCAN_USBBUS1, vcan0, COM4, 0)")
    parser.add_argument("--bitrate", type=int, default=500000, help="CAN bus bitrate in bps (default: 500000)")
    parser.add_argument("--host", default="127.0.0.1", help="WebSocket bind host (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8765, help="WebSocket bind port (default: 8765)")
    parser.add_argument("--show-feedback", action="store_true", help="Print cyclic 0x210 BCM_STATUS_FB frames in terminal")
    args = parser.parse_args()

    bridge = CANWebSocketBridge(
        interface=args.interface,
        channel=args.channel,
        bitrate=args.bitrate,
        quiet_feedback=not args.show_feedback,
    )
    try:
        asyncio.run(bridge.run(args.host, args.port))
    except KeyboardInterrupt:
        print("\n[SYSTEM] CAN WebSocket Bridge stopped.")


if __name__ == "__main__":
    main()
