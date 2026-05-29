# forza-g923-leds

RPM LED controller for the Logitech G923 racing wheel using Forza Horizon 6 telemetry data.

Forza sends real-time engine data over UDP. This script parses it and drives the six RPM LEDs on the G923 wheel in sync with the engine rev range — car-agnostic, using each car's actual idle and redline RPM.

---

## Features

- **v1** — Progressive LED bar (green → green → red → red → blue → blue), blinks at 80% of redline
- **v2** — Same as v1, plus rev limiter detection: urgent 20 Hz blink when the engine is pinned against the redline for more than 0.2 s
- **debug_rpm.py** — Diagnostic tool: shows raw packet size and RPM values without touching the wheel

---

## Requirements

- Python 3.8+
- [hidapi](https://github.com/trezor/cython-hidapi): `pip install hidapi`
- Logitech G923 racing wheel (PID `0xC266`, `0xC2A0`, or `0xC2A1`)
- Forza Horizon 6 (PC)

On Windows you may need to run the script as Administrator if the HID device cannot be opened.

---

## Forza configuration

1. Open **Settings > HUD and Gameplay**
2. Enable **Data Out** (UDP Telemetry ON)
3. Set **Data Out IP Address**: `127.0.0.1`
4. Set **Data Out Port**: `5607`
5. Set **Data Out Packet Format**: `Sled`

---

## Usage

Run v1 (stable):

```bash
python forza_g923_leds.py
```

Run v2 (with rev limiter detection):

```bash
python forza_g923_leds_v2.py
```

Run the diagnostic tool (close the main script first):

```bash
python debug_rpm.py
```

Press `Ctrl+C` to exit. The script turns off all LEDs cleanly on exit.

---

## Tunable constants

All constants are at the top of each script:

| Constant | Default | Description |
|---|---|---|
| `LED_START_RATIO` | `0.0` | RPM ratio at which the first LED lights up (0 = just above idle) |
| `BLINK_RATIO` | `0.80` | RPM ratio at which all LEDs start blinking |
| `BLINK_HZ` | `10` | Blink frequency in normal mode (Hz) |
| `LIMITER_RATIO` | `0.98` | (v2) RPM threshold to detect rev limiter |
| `LIMITER_HOLD_SECS` | `0.2` | (v2) Seconds at limiter before urgent blink activates |
| `LIMITER_HZ` | `20` | (v2) Urgent blink frequency (Hz) |

---

## How it works

```
Forza UDP:5607 → parse_forza_packet() → calculate_led_mask() → send_leds() → G923 HID
```

The RPM ratio is idle-based: `ratio = (current_rpm - idle_rpm) / (max_rpm - idle_rpm)`. Forza sends per-car idle RPM, so the LED progression adapts to every car automatically.

The G923 accepts an 8-byte HID output report. Two mask bytes control the six LEDs:

```
byte1: bit0=green1  bit1=green2  bit2=red1  bit3=red2  bit4=blue1
byte2: bit0=blue2
```

LED commands only work on HID interface `usage_page=0x1, usage=4`. The wheel exposes four interfaces; the others do not accept the `0xF8` command.

---

## License

MIT
