# Car Simulation — 3D BMW X5 BCM Visualizer (UART & CAN Bus)

Interactive 3D automotive **Body Control Module (BCM)** simulator built with Three.js, featuring a rigged **2019 BMW X5 xDrive30d** model and bidirectional **UART (Web Serial)** + **CAN Bus (WebSocket Bridge & Direct SLCAN)** communication for software simulation and Hardware-in-the-Loop (HIL) microcontroller testing (STM32 / TI / ESP32).

---

## Features

- **Rigged 3D 2019 BMW X5 xDrive30d (`car_bmw.html`)**
  - 4 swinging doors (`FL`, `FR`, `RL`, `RR`) with floating 3D `+` hotspots
  - 4 animated roll-down / roll-up door windows (`0%–100%` press-and-hold + auto roll-up on lock)
  - Left & right folding side mirrors with integrated amber turn-signal LED strips
  - Hinged rear liftgate / tailgate (opens upward with rear glass, spoiler, badges & inner taillights)
  - **Top-Left `ENGINE START STOP` Push-Button:** Brushed metallic circular ignition button with glowing emerald LED; starting the engine automatically turns ON `LOW` beam headlights & taillights, and stopping turns them OFF
  - **3D Exterior Lighting Simulation:** `OFF`, `DRL`, `LOW` beam, `HIGH` beam (BMW Laserlight volumetric beams, lens glow halos, floor illumination pools, SpotLights, crimson 3D taillights), plus 1× turn signals and continuous 4-way `Hazard` blinkers
  - **Dimmed Front Windshield & Wiper System:** Dedicated smoked/dimmed front windshield (`30%–92%` live Dimmer slider) with rigged factory front wipers (`Wiper_L` & `Wiper_R`: `OFF` with auto-park, `SINGLE 1×`, `INT`, `LOW`, `HIGH`) and a **`Kính Lái`** front camera preset
  - **Windshield Washer Water Spray System:** Dual hood-cowl fan-spray jets, 340 animated 3D water-droplet particles, live wet-glass droplet overlay cleared along the exact swept arcs of both wiper blades, Hold-to-Spray & Auto-Wash (2 clean-up passes), and a depleting/refillable washer fluid gauge
  - Works directly via `file://` double-click (via `bmw_x5_model.js`) or over HTTP (`bmw_x5_rigged.glb`)
- **Three Communication Modes**
  1. **UART (Web Serial):** Direct connection to MCU UART (`ASCII \n`, `Auto`, or `Raw Enum Byte 0x00..0x06`)
  2. **CAN (WebSocket Bridge):** Connects to `can_bridge.py` (`ws://127.0.0.1:8765`) for **zero-dependency Virtual CAN simulation** or real USB-CAN hardware (`PCAN`, `Vector`, `CANable/gs_usb`, `SocketCAN`, `Kvaser`)
  3. **CAN (Direct SLCAN):** Speaks Lawicel/SLCAN ASCII frames (`t11020001\r`) directly over Chrome/Edge Web Serial with no local server

---

## BCM Command Specification (`Fob_CmdReqType`)

| Enum Value | Command Name | Alias | BCM Behavior |
| :---: | :--- | :--- | :--- |
| `0` (`0x00`) | `FOB_DOOR_LOCK_CMD` | — | Lock doors, close ajar doors, fold mirrors, turn engine & exterior lights OFF, auto roll-up windows to 100%, flash turn signals 1× |
| `1` (`0x01`) | `FOB_DOOR_UNLOCK_CMD` | `FOB_DOOR_OPEN_CMD` | Unlock doors, unfold mirrors (engine stays OFF), stop windows, flash turn signals 1× |
| `2` (`0x02`) | `FOB_WINDOW_DOWN_CMD` | — | *(Requires Engine OFF)* Unfold mirrors, continuously lower windows while held, flash turn signals 1× |
| `3` (`0x03`) | `FOB_WINDOW_UP_CMD` | — | *(Requires Engine OFF)* Fold mirrors, continuously raise windows while held, flash turn signals 1× |
| `4` (`0x04`) | `FOB_TRUNK_LOCK_CMD` | `FOB_TRUNK_CMD` | Toggle rear tailgate open/closed, flash turn signals 1× |
| `5` (`0x05`) | `FOB_NO_REQ_CMD` | — | Immediately stop active window travel (auto-sent when releasing hold buttons) |
| `6` (`0x06`) | `FOB_START_CMD` | — | Remote start (Engine ON, auto-turns lights ON `LOW`, idle vibration), unfold mirrors, flash turn signals 1× |

### Extended Simulation Commands (UART / Bus Monitor / UI)

| Category | ASCII Commands | Behavior |
| :--- | :--- | :--- |
| **Ignition** | `ENGINE_START`, `ENGINE_STOP`, `ENGINE_TOGGLE` | Mirrors the top-left `ENGINE START STOP` button (auto turns lights ON `LOW` / OFF) |
| **Wipers** | `WIPER_OFF`, `WIPER_SINGLE`, `WIPER_INT`, `WIPER_LOW`, `WIPER_HIGH` | Controls driver & passenger front wipers with automatic return-to-park |
| **Washer Spray** | `WASHER_ON`, `WASHER_OFF`, `WASHER_AUTO`, `WASHER_REFILL` | Dual cowl water spray jets + automatic wash-wipe cycle + fluid reservoir refill |
| **Exterior Lights** | `LIGHTS_OFF`, `LIGHTS_DRL`, `LIGHTS_LOW`, `LIGHTS_HIGH`, `HAZARD_ON`, `HAZARD_OFF` | Controls DRL, Low Beam, High Beam (Laserlight), taillights, and 4-way Hazard blinkers |

---

## CAN Bus Protocol Simulation

### Architecture

```text
┌─────────────────────────────┐         CAN Bus (500 kbps)         ┌────────────────────────┐
│  External CAN Tool / ECU    │  ◄──── 0x110 FOB_CMD_REQ ────────► │     can_bridge.py      │
│  (can_test_sender.py,       │  ◄──── 0x210 BCM_STATUS_FB ──────► │  (Virtual or hardware  │
│   CANoe, SavvyCAN, STM32)   │                                    │   via python-can)      │
└─────────────────────────────┘                                    └───────────┬────────────┘
                                                                               │ WebSocket
                                                                               │ ws://127.0.0.1:8765
                                                                               ▼
                                                                   ┌────────────────────────┐
                                                                   │      car_bmw.html      │
                                                                   │  3D BMW X5 BCM Engine  │
                                                                   └────────────────────────┘
```

### CAN Matrix (`bcm_car_access.dbc`)

Standard 11-bit CAN IDs (import `bcm_car_access.dbc` into **Vector CANoe**, **SavvyCAN**, **Busmaster**, or Python `cantools`):

| CAN ID | Message Name | Direction | Cycle | DLC | Payload Layout |
| :--- | :--- | :--- | :--- | :---: | :--- |
| **`0x110`** | `FOB_CMD_REQ` | Keyfob / ECU → BCM | Event | `2` | **Byte 0:** `Fob_CmdReqType` (`0x00..0x06`)<br>**Byte 1 `[3:0]`:** `Alive_Counter` (`0..15`) |
| **`0x111`** | `WIPER_WASH_REQ` *(ext.)* | ECU → BCM | Event | `2` | **Byte 0:** Wiper (`0=OFF`, `1=SINGLE`, `2=INT`, `3=LOW`, `4=HIGH`)<br>**Byte 1:** Washer (`0=OFF`, `1=Hold ON`, `2=Auto Wash`) |
| **`0x112`** | `LIGHTS_CMD_REQ` *(ext.)* | ECU → BCM | Event | `2` | **Byte 0:** Lights (`0=OFF`, `1=DRL`, `2=LOW`, `3=HIGH`)<br>**Byte 1:** Hazard (`0=OFF`, `1=ON`) |
| **`0x210`** | `BCM_STATUS_FB` | BCM → CAN Bus | Cyclic `100 ms` | `4` | **Byte 0:** Flags (`b0:Locked`, `b1:EngineOn`, `b2:MirrorsFolded`, `b3:TrunkOpen`, `b4:BlinkerActive`)<br>**Byte 1:** Door Ajar (`b0:FL`, `b1:FR`, `b2:RL`, `b3:RR`)<br>**Byte 2:** `WindowPos_Pct` (`0..100`)<br>**Byte 3:** `WindowMotion` (`0=STOP`, `1=UP`, `2=DOWN`) |

---

### Option 1: Pure Software Virtual CAN Simulation (No Hardware or `pip install` Needed)

`can_bridge.py` and `can_test_sender.py` include a built-in zero-dependency Python 3 virtual CAN + WebSocket server, so you can run the complete CAN workflow immediately:

1. **Start the CAN ↔ WebSocket Bridge:**
   ```bash
   python can_bridge.py
   ```
   *(Add `--show-feedback` if you also want cyclic `0x210` telemetry frames printed in the bridge terminal.)*

2. **Connect the 3D BMW X5 Simulator:**
   - Open `car_bmw.html` in Chrome or Edge.
   - In the top red header bar, switch the transport dropdown from `UART (Serial)` to **`CAN (WebSocket)`**.
   - Keep `ws://127.0.0.1:8765` and click **`Kết nối CAN`**.

3. **Inject CAN Frames & Observe Live `0x210` Feedback:**
   - **Automated workflow demo** (unlock → hold window down → stop → open/close trunk → lock + fold mirrors + auto roll-up → remote start):
     ```bash
     python can_test_sender.py --demo
     ```
   - **Interactive CLI injector** (type `0..6` or raw frames like `110#0401`):
     ```bash
     python can_test_sender.py
     ```
   - **One-shot CAN frame:**
     ```bash
     python can_test_sender.py --send 110#0401
     ```
   - You can also type raw CAN frames directly inside the **Bus Monitor** tab in `car_bmw.html` (e.g., `110#0600`).

---

### Option 2: Real CAN Hardware / Virtual Drivers (`python-can`)

To connect a physical USB-CAN adapter or Vector/Linux virtual CAN bus, install the optional dependencies:

```bash
pip install -r requirements.txt
```

Then start `can_bridge.py` with your interface:

```bash
# PEAK PCAN-USB (Windows / Linux)
python can_bridge.py --interface pcan --channel PCAN_USBBUS1 --bitrate 500000

# Vector VN16xx or Vector XL Virtual Channel (Windows)
python can_bridge.py --interface vector --channel 0 --bitrate 500000

# CANable / candleLight (gs_usb)
python can_bridge.py --interface gs_usb --channel 0 --bitrate 500000

# Linux SocketCAN (vcan0 or can0)
python can_bridge.py --interface socketcan --channel vcan0

# Lawicel SLCAN serial adapter via python-can
python can_bridge.py --interface slcan --channel COM4 --bitrate 500000
```

---

### Option 3: Direct SLCAN Over Web Serial (Zero Local Server)

If you have a Lawicel/SLCAN USB-CAN dongle (e.g., CANable in SLCAN firmware) or an STM32/ESP32 CAN-to-UART gateway:

1. Open `car_bmw.html` in Chrome or Edge.
2. Select **`CAN (SLCAN)`** in the header bar, pick your serial baud rate (`115200`) and CAN bitrate (`S6 = 500 kbps`).
3. Click **`Kết nối SLCAN`** and select your COM port.
   - On connect, the app automatically sends `C\rS6\rO\r` to initialize the CAN channel.
   - Incoming/outgoing frames use standard Lawicel ASCII format, e.g. `t11020401\r` (`ID=0x110`, `DLC=2`, `DATA=04 01`).

#### STM32 HAL CAN Firmware Example (`0x110`)

```c
void Send_FobCmd_CAN(Fob_CmdReqType cmd) {
    static uint8_t alive = 0;
    CAN_TxHeaderTypeDef hdr = {0};
    uint8_t data[2] = { (uint8_t)cmd, (alive++) & 0x0F };
    uint32_t mailbox;

    hdr.StdId = 0x110;
    hdr.IDE   = CAN_ID_STD;
    hdr.RTR   = CAN_RTR_DATA;
    hdr.DLC   = 2;
    HAL_CAN_AddTxMessage(&hcan1, &hdr, data, &mailbox);
}
```

---

## UART Mode (Web Serial)

1. Open `car_bmw.html` in Chrome or Edge.
2. Keep the transport dropdown on **`UART (Serial)`**, pick RX mode (`ASCII (\n)`, `Auto`, or `Raw Enum Byte`) and baud rate (default `115200`).
3. Click **`Kết nối UART`** and select your microcontroller's serial port.
4. Transmit either enum strings (`FOB_DOOR_LOCK_CMD\n`), ASCII digits (`0\n..6\n`), or raw 1-byte `uint8_t` values (`0x00..0x06`).

---

## Repository Files

| File | Description |
| :--- | :--- |
| `car_bmw.html` | Main 3D BMW X5 BCM simulator UI, Three.js scene, engine start/stop, exterior lights, dimmed windshield, wipers, washer spray, UART & CAN (WebSocket/SLCAN) transport |
| `bmw_x5_rigged.glb` | Pre-rigged 2019 BMW X5 GLB model with pivoted doors, roll-down windows, folding mirrors, tailgate, separate front windshield, front wipers & light materials |
| `bmw_x5_model.js` | Base64-encoded bundle of `bmw_x5_rigged.glb` for zero-CORS `file://` loading |
| `2019_bmw_x5_xdrive30d.glb` | Original unmodified Sketchfab 2019 BMW X5 source GLB |
| `bcm_car_access.dbc` | CAN database defining `0x110 FOB_CMD_REQ` and `0x210 BCM_STATUS_FB` signals and value tables |
| `can_bridge.py` | Local CAN ↔ WebSocket bridge (built-in Virtual CAN + optional `python-can` hardware support) |
| `can_test_sender.py` | Interactive / automated CAN frame injector and `0x210` telemetry monitor |
| `requirements.txt` | Optional `python-can` and `cantools` dependencies for real CAN hardware |
| `BCM_Specification.docx` | Body Control Module functional specification document |

---

## 3D Model License & Attribution

- **3D Model:** [2019 BMW X5 xDrive30d](https://sketchfab.com/3d-models/2019-bmw-x5-xdrive30d-850fb32f984c4630969840fc61f44902) by **Ddiaz Design** (`@ddiaz-design`)
- **License:** [CC Attribution-NonCommercial-ShareAlike 4.0 (CC BY-NC-SA 4.0)](http://creativecommons.org/licenses/by-nc-sa/4.0/)
