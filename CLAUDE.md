# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this project does

Bridges Forza Horizon 6 UDP telemetry to the RPM LED bar on a Logitech G923 racing wheel (PID `0xC266`). The game sends engine data at ~60 Hz over UDP; this script parses it and sends HID output reports to the wheel to animate the LEDs in real time.

## Setup

```bash
pip install hidapi
```

Run v1 (stable) or v2 (rev limiter detection):

```bash
python forza_g923_leds.py
python forza_g923_leds_v2.py
```

Forza must have **Data Out** enabled: Settings → HUD & Gameplay → UDP Telemetry ON, IP `127.0.0.1`, port `5607`, format `Sled`.

## Architecture

The data flow is strictly one-directional:

```
Forza (UDP:5607) → parse_forza_packet() → calculate_led_mask() → send_leds() → G923 HID
```

**Key design decisions:**

- **RPM ratio is idle-based**: `ratio = (current_rpm - idle_rpm) / (max_rpm - idle_rpm)`. This uses the car's usable rev range (Forza sends `EngineIdleRpm` per car), making the LED progression car-agnostic.
- **Two HID bytes**: The G923 uses two mask bytes in the report `[0x00, 0xF8, 0x12, mask1, mask2, 0x00, 0x00, 0x00]`. `mask1` controls LEDs 1–5, `mask2 bit0` controls LED 6 (second blue). Earlier Logitech wheels (G29/G920) only use `mask1`.
- **HID interface selection**: The G923 exposes 4 HID interfaces. LED commands only work on `usage_page=0x1, usage=4` (Generic Desktop / Joystick, `MI_00`). The vendor-specific `0xFF00` interfaces do not accept the `0xF8` command.
- **Blink is time-based, not frame-based**: `blink_state` toggles on a wall-clock timer independent of UDP packet rate, ensuring consistent frequency regardless of game framerate.

## G923 LED physical map

```
byte1: bit0=green1  bit1=green2  bit2=red1  bit3=red2  bit4=blue1
byte2: bit0=blue2
```

Progression order (low→high RPM): green → green → red → red → blue → blue → all blink.

## Constants to tune

All in the top section of each file:

| Constant | Default | Effect |
|---|---|---|
| `LED_START_RATIO` | `0.0` | Ratio at which first LED lights (0 = just above idle) |
| `BLINK_RATIO` | `0.80` | Ratio at which all LEDs start blinking |
| `BLINK_HZ` | `10` | Blink frequency in normal mode |
| `LIMITER_RATIO` | `0.98` | (v2) RPM threshold to detect rev limiter |
| `LIMITER_HOLD_SECS` | `0.2` | (v2) Seconds at limiter before urgent blink activates |
| `LIMITER_HZ` | `20` | (v2) Urgent blink frequency |

## Forza packet format

Forza sends a C struct serialized in little-endian (`<iIfff...`). The three RPM fields used are at fixed indices regardless of total packet size (324 bytes in FH6 "Car Dashboard" format vs 232 bytes in older "Sled"):

- Index 2: `EngineMaxRpm`
- Index 3: `EngineIdleRpm`
- Index 4: `CurrentEngineRpm`
