# Car Simulation — 3D BMW X5 BCM Visualizer (UART & CAN Bus)

Interactive 3D automotive **Body Control Module (BCM)** simulator built with Three.js, featuring a rigged **2019 BMW X5 xDrive30d** model and bidirectional **UART (Web Serial)** + **CAN Bus (WebSocket Bridge & Direct SLCAN)** communication for software simulation and Hardware-in-the-Loop (HIL) microcontroller testing (STM32 / TI / ESP32).

---

## Features

- **Rigged 3D 2019 BMW X5 xDrive30d (`car_bmw.html`)**
  - 4 swinging doors (`FL`, `FR`, `RL`, `RR`) with floating 3D `+` hotspots
  - **Realistic 4 Door Windows (`WIN_DOWN` / `WIN_UP`):** Glossy BMW solar-tinted front windows & factory privacy-tinted rear windows (plus matching stationary rear quarter-glass) with subtle diagonal reflection sheen, 3D polished beveled safety-glass top rims, dynamic per-door beltline clipping planes (zero poke-through even with doors swung open), smooth electric regulator acceleration/soft-stop easing (`0%–100%` press-and-hold + auto roll-up on lock), and a **`👀 Góc kính cửa`** camera shortcut
  - Left & right folding side mirrors with integrated amber turn-signal LED strips
  - Hinged rear liftgate / tailgate (opens upward with rear glass, spoiler, CHMSL 3rd brake light, badges, inner taillights, twin license plate lamps & white reverse lamps)
  - **Top-Left `ENGINE START STOP` Push-Button:** Brushed metallic circular ignition button with glowing emerald LED; starting the engine automatically turns ON `LOW` beam headlights & taillights, and stopping turns them OFF
  - **BCM Exterior Lighting & Wiper-Washer Suite (`BCM_Specification.docx` — Complete 12/12 Features):**
    - **Spec #1 — Daytime Running Lamp (DRL):** Automatic 6-lamp interlock (`Position`, `Low`, `High`, `Fog`, `Hazard`, `L/R Turn` OFF → `BCM_DaytimeLampSts = 0x01`), side-isolated left/right amber turn blinkers, and `Pos Fault (0x02)`
    - **Spec #2 — Position Lamp & License Plate Lamp:** Active in `POS`/`LOW`/`HIGH` (`BCM_PositionLampSts` & `BCM_LicensePlateLampSts`), twin 3D warm-white LED rear license plate lamps on `Trunk` with **`👀 Góc biển số`** camera view, and independent `Pos` / `Plate` faults (`0x02`)
    - **Spec #3 — Low Beam Lamp (500 ms Turn-OFF Delay):** Immediate ON in `LOW`/`HIGH`, exact **500 ms Turn-OFF delay** when switching to `POS`/`OFF` (live countdown progress bar + DRL interlock coordination), and `Low Fault (0x02)`
    - **Spec #4 — High Beam Lamp:** Active in `HIGH` (`BCM_HighBeamLampSts = 0x01`, blue `≡D ON` telltale, BMW Laserlight long-range cones), OFF in `LOW`/`POS`/`OFF` (`0x00`), and `High Fault (0x02)`
    - **Spec #5 — Brake Lamp:** Active when `VCU_BrakePedalSts = 0x02 (Pressed)` **OR** `EBS_EmerBrakeReq = 0x01 (Request)`, 3D rear roof-spoiler **CHMSL (3rd Brake Light)** + high-intensity crimson brake halos & rear `PointLight`, and `Brake Fault (0x02)`
    - **Spec #6 — Reverse Lamp & Reverse Buzzer:** Active in `VCU_DriveGearSts = 0x02 (R)` (`P`/`N`/`R`/`D` selector), twin 3D white LED tailgate reversing lamps + rear ground illumination, optional Reverse Buzzer (`Buzzer Equipped` toggle, visual `🔊 BEEP!` pulse & gentle Web Audio chime), and independent `Rev` / `Buz` faults (`0x02`)
    - **Spec #7 — Turn Lamp (Left / Right):** 3-way turn switch (`LEFT` / `OFF` / `RIGHT`), side-isolated front eyebrow, side-mirror (`Mirror_FL`/`Mirror_FR`), and rear corner amber LEDs, DRL interlock, Hazard/ESS priority preservation, and independent `Left Fault` / `Right Fault` (`0x02`)
    - **Spec #8 — Hazard Warning Lamp:** Deterministic **`400 ms ON / 400 ms OFF`** (`75 cycles/min`) oscillator toggling `BCM_LeftTurnLampSts` & `BCM_RightTurnLampSts` (`0x01 ↔ 0x00`, or `0x02` on fault) in lockstep with all 3D blinkers, DRL interlock, and `Hazard > Turn` priority
    - **Spec #9 — Emergency Braking Lamp (ESS):** Triggered by `EBS_EmerBrakeReq = 0x01`; fast **`200 ms ON / 200 ms OFF`** (`150 cycles/min`) all-turn flash + exact **`3.0 s` post-flash countdown** when `EBS_EmerBrakeReq` drops `0x01 → 0x00`, strict 3-tier priority **`ESS > Hazard > Turn`** with automatic handback, and synchronized L/R fault override
    - **Spec #10 — Front Fog Lamp:** Active when **`Switch == POS` AND `Front Fog Switch ON`** (`BCM_FFogLampSts = 0x01`), twin 3D warm-white lower M-Sport bumper fog LEDs + wide road light pools, **`👀 Đầu xe`** camera shortcut, and `FFog Fault (0x02)`
    - **Spec #11 — Rear Fog Lamp:** Active when **`Switch == POS` AND `Rear Fog Switch ON`** (`BCM_RFogLampSts = 0x01`), twin 3D ruby-red lower rear-bumper fog LED bars + crimson rear glow halos, **`👀 Đuôi xe`** camera shortcut, and `RFog Fault (0x02)`
    - **Spec #12 — Wiper & Washer Control (Exact Spec Timings):** Smoked/dimmed front windshield (`30%–92%` live Dimmer slider) with rigged front wipers (`Wiper_L` & `Wiper_R`) at exact spec rates (**`INT`** `3.0 s` pause at `30 wipes/min`, **`LOW`** `30 wipes/min`, **`HIGH`** `50 wipes/min`, **`HIGH → OFF`** step-down to `LOW 30 wipes/min` until `PARK`), plus dual hood-cowl fan-spray washer jets (340 animated droplets, swept wet-glass clearing, fluid gauge) with **`0.5 s` wiper start delay**, **`10.0 s` max continuous spray cutoff latch**, **`1` additional LOW-speed wipe cycle** on release, and instant continuous LOW spray when re-pressed during the extra wipe!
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
| **Wipers (Spec #12)** | `WIPER_OFF`, `WIPER_SINGLE`, `WIPER_INT`, `WIPER_LOW`, `WIPER_HIGH` | Exact spec speeds (`INT 3s`, `LOW 30/min`, `HIGH 50/min`) + `HIGH → OFF` step-down to LOW until `PARK` |
| **Washer Spray (Spec #12)** | `WASHER_ON`, `WASHER_OFF`, `WASHER_AUTO`, `WASHER_REFILL` | Dual cowl jets with `0.5 s` wiper start delay, `10.0 s` max continuous spray cutoff, `1` extra LOW wipe on release, & fluid refill |
| **Exterior Lights (Spec #1–#4, #7–#11)** | `LIGHTS_OFF`, `LIGHTS_POS`, `LIGHTS_LOW`, `LIGHTS_HIGH`, `TURN_LEFT`, `TURN_RIGHT`, `TURN_OFF`, `HAZARD_ON`, `HAZARD_OFF`, `FFOG_ON`, `FFOG_OFF`, `RFOG_ON`, `RFOG_OFF` | Controls DRL, Position, Plate, Low Beam (500 ms OFF delay), High Beam, L/R Turn, 400 ms Hazard, Front Fog, and Rear Fog (`Switch == POS`) |
| **Braking & Gear (Spec #5–#6, #9)** | `BRAKE_ON`, `BRAKE_OFF`, `EBS_ON`, `EBS_OFF`, `GEAR_P`, `GEAR_N`, `GEAR_R`, `GEAR_D` | Controls `VCU_BrakePedalSts`, `EBS_EmerBrakeReq` (Brake + 200 ms ESS + 3 s post-flash), and `VCU_DriveGearSts` (`R` Reverse Lamp & Buzzer) |
| **Fault Injection (`0x02`)** | `POS_FAULT_ON/OFF`, `PLATE_FAULT_ON/OFF`, `LOW_FAULT_ON/OFF`, `HIGH_FAULT_ON/OFF`, `BRAKE_FAULT_ON/OFF`, `REV_FAULT_ON/OFF`, `BUZZER_FAULT_ON/OFF`, `LTURN_FAULT_ON/OFF`, `RTURN_FAULT_ON/OFF`, `FFOG_FAULT_ON/OFF`, `RFOG_FAULT_ON/OFF` | Injects or clears `0x02 (FAULT)` status independently for every BCM lighting / buzzer output |

---

## CAN Bus Protocol Simulation

### Architecture

```text
┌─────────────────────────────┐         CAN Bus (500 kbps)         ┌────────────────────────┐
│  External CAN Tool / ECU    │  ◄── 0x110 FOB / 0x113 VCU_EBS ──► │     can_bridge.py      │
│  (can_test_sender.py,       │  ◄── 0x210 BCM / 0x211 LIGHTS  ──► │  (Virtual or hardware  │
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
| **`0x112`** | `LIGHTS_CMD_REQ` | ECU → BCM | Event | `3` | **Byte 0:** `LightSwitchReq` (`0=OFF`, `1=POS`, `2=LOW`, `3=HIGH`)<br>**Byte 1:** `b0:HazardSwitchReq`, `b1:FrontFogSwitchReq`, `b2:RearFogSwitchReq`<br>**Byte 2 *(opt.)*:** `TurnSwitchReq` (`0=OFF`, `1=LEFT`, `2=RIGHT`) |
| **`0x113`** | `VCU_EBS_CTRL` | VCU / EBS → BCM | Event | `2` | **Byte 0 `[1:0]`:** `VCU_BrakePedalSts` (`1=Released`, `2=Pressed`)<br>**Byte 0 `[3:2]`:** `EBS_EmerBrakeReq` (`0=NoReq`, `1=Request`)<br>**Byte 0 `[7:4]`:** `VCU_DriveGearSts` (`0=P`, `1=N`, `2=R`, `3=D`) |
| **`0x210`** | `BCM_STATUS_FB` | BCM → CAN Bus | Cyclic `100 ms` | `4` | **Byte 0:** Flags (`b0:Locked`, `b1:EngineOn`, `b2:MirrorsFolded`, `b3:TrunkOpen`, `b4:BlinkerActive`)<br>**Byte 1:** Door Ajar (`b0:FL`, `b1:FR`, `b2:RL`, `b3:RR`)<br>**Byte 2:** `WindowPos_Pct` (`0..100`)<br>**Byte 3:** `WindowMotion` (`0=STOP`, `1=UP`, `2=DOWN`) |
| **`0x211`** | `BCM_LIGHT_STS` | BCM → CAN Bus | Event + Cyclic `100 ms` | `4` | *(2-bit lamp enum: `0=OFF`, `1=ON`, `2=FAULT`)*<br>**Byte 0:** `[1:0]` `BCM_DaytimeLampSts`, `[3:2]` `BCM_PositionLampSts`, `[5:4]` `BCM_LicensePlateLampSts`, `[7:6]` `BCM_LowBeamLampSts`<br>**Byte 1:** `[1:0]` `BCM_HighBeamLampSts`, `[3:2]` `BCM_BrakeLampSts`, `[5:4]` `BCM_ReverseLampSts`, `[7:6]` `BCM_ReverseBuzzerSts`<br>**Byte 2:** `[1:0]` `BCM_LeftTurnLampSts`, `[3:2]` `BCM_RightTurnLampSts`, `[5:4]` `BCM_FFogLampSts`, `[7:6]` `BCM_RFogLampSts`<br>**Byte 3:** `[1:0]` `BCM_WiperMotorSts` (`0=PARK`, `1=LOW_30WPM`, `2=HIGH_50WPM`), `[2]` `BCM_WasherPumpSts`, `[3]` `BCM_WasherCutoffSts` |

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
   - You can also type raw CAN frames directly inside the **Bus Monitor** tab in `car_bmw.html` (e.g., `110#0600` for Remote Start, `112#000001` for Left Turn, `112#0102` for POS + Front Fog, `112#0104` for POS + Rear Fog, `113#02` for Brake Pressed, `113#05` for EBS Emergency Braking ESS, `113#21` for Gear R Reverse, or `113#22` for Brake + Reverse together).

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
| `car_bmw.html` | Main 3D BMW X5 BCM simulator UI, Three.js scene, realistic tinted door windows with beltline clipping, engine start/stop, complete BCM Spec Features #1–#12 (exterior lighting, ESS, fog lamps, exact-timing wipers & washer spray), UART & CAN (WebSocket/SLCAN) transport |
| `bmw_x5_rigged.glb` | Pre-rigged 2019 BMW X5 GLB model with pivoted doors, roll-down windows, folding mirrors, tailgate, separate front windshield, front wipers & light materials |
| `bmw_x5_model.js` | Base64-encoded bundle of `bmw_x5_rigged.glb` for zero-CORS `file://` loading |
| `2019_bmw_x5_xdrive30d.glb` | Original unmodified Sketchfab 2019 BMW X5 source GLB |
| `bcm_car_access.dbc` | CAN database defining `0x110 FOB_CMD_REQ`, `0x112 LIGHTS_CMD_REQ`, `0x113 VCU_EBS_CTRL`, `0x210 BCM_STATUS_FB`, and `0x211 BCM_LIGHT_STS` (4-byte lighting + wiper/washer telemetry) signals and value tables |
| `can_bridge.py` | Local CAN ↔ WebSocket bridge (built-in Virtual CAN + optional `python-can` hardware support, live decoders for `0x110`/`0x112`/`0x113`/`0x210`/`0x211`) |
| `can_test_sender.py` | Interactive / automated CAN frame injector and `0x210` telemetry monitor |
| `requirements.txt` | Optional `python-can` and `cantools` dependencies for real CAN hardware |
| `BCM_Specification.docx` | Body Control Module functional specification document |

---

## 3D Model License & Attribution

- **3D Model:** [2019 BMW X5 xDrive30d](https://sketchfab.com/3d-models/2019-bmw-x5-xdrive30d-850fb32f984c4630969840fc61f44902) by **Ddiaz Design** (`@ddiaz-design`)
- **License:** [CC Attribution-NonCommercial-ShareAlike 4.0 (CC BY-NC-SA 4.0)](http://creativecommons.org/licenses/by-nc-sa/4.0/)
