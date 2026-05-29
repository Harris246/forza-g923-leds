"""
Forza Horizon 6 → Logitech G923 RPM LEDs  v2.0
New in v2: rev limiter detection — urgent blink (20 Hz) when the engine
           stays against the RPM ceiling for over 0.2 s (shift NOW).
Requirements: pip install hidapi
Forza setup: Settings > HUD & Gameplay > UDP Data Out = ON
             IP: 127.0.0.1  Port: 5607  Format: "Sled"
"""

import hid
import socket
import struct
import time

# ── Configuration ──────────────────────────────────────────────
UDP_PORT          = 5607
LED_START_RATIO   = 0.0    # First LED lights just above idle RPM
BLINK_RATIO       = 0.80   # All LEDs blink at 80% of the car's max RPM
BLINK_HZ          = 10     # Normal blink frequency (times per second)
LIMITER_HZ        = 20     # Urgent blink frequency when rev limiter is hit
LIMITER_RATIO     = 0.98   # RPM threshold to detect rev limiter (98% of max)
LIMITER_HOLD_SECS = 0.2    # Seconds at the limiter before urgent blink activates

# G923 Product IDs (Logitech vendor = 0x046D)
G923_PIDS = [0xC2A0, 0xC2A1, 0xC266]

# ── Forza "Sled" UDP packet format ─────────────────────────────
FORZA_SLED_FMT  = "<iIffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff"
FORZA_SLED_SIZE = struct.calcsize(FORZA_SLED_FMT)

FIELD_ENGINE_MAX_RPM     = 2
FIELD_ENGINE_IDLE_RPM    = 3
FIELD_CURRENT_ENGINE_RPM = 4


def find_g923():
    candidates = [d for d in hid.enumerate(0x046D, 0) if d['product_id'] in G923_PIDS]
    for d in candidates:
        if d['usage_page'] == 0x1 and d['usage'] == 4:
            return d['path']
    if candidates:
        return candidates[0]['path']
    return None


def send_leds(device, mask1, mask2=0x00):
    device.write([0x00, 0xF8, 0x12, mask1, mask2, 0x00, 0x00, 0x00])


def parse_forza_packet(data):
    if len(data) < FORZA_SLED_SIZE:
        return None, None, None
    fields = struct.unpack_from(FORZA_SLED_FMT, data)
    max_rpm = fields[FIELD_ENGINE_MAX_RPM]
    if max_rpm <= 0:
        return None, None, None
    return fields[FIELD_CURRENT_ENGINE_RPM], max_rpm, fields[FIELD_ENGINE_IDLE_RPM]


def calculate_led_mask(ratio, blink_state, limiter_active):
    """Returns (mask1, mask2) for the G923 HID command.
    Progression: green→green→red→red→blue→blue (solid), then all blink.
    When rev limiter is active, blink frequency doubles (handled in main loop).
    """
    # G923 physical map — byte1: green1, green2, red1, red2, blue1 | byte2 bit0: blue2
    LED_STEPS = [
        (0b00001, 0x00),  # 1: green
        (0b00011, 0x00),  # 2: green, green
        (0b00111, 0x00),  # 3: green, green, red
        (0b01111, 0x00),  # 4: green, green, red, red
        (0b11111, 0x00),  # 5: green, green, red, red, blue
        (0b11111, 0x01),  # 6: green, green, red, red, blue, blue
    ]

    if ratio < LED_START_RATIO:
        return 0x00, 0x00

    tramo = (BLINK_RATIO - LED_START_RATIO) / 6
    n = max(0, min(5, int((ratio - LED_START_RATIO) / tramo)))
    mask1, mask2 = LED_STEPS[n]

    if (ratio >= BLINK_RATIO or limiter_active) and not blink_state:
        return 0x00, 0x00

    return mask1, mask2


def main():
    print("Looking for Logitech G923...")
    path = find_g923()
    if not path:
        print("ERROR: G923 not found. Connect the wheel and try again.")
        return

    wheel = hid.device()
    wheel.open_path(path)
    wheel.set_nonblocking(True)
    print(f"G923 connected: {wheel.get_product_string()}")

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind(("127.0.0.1", UDP_PORT))
    sock.settimeout(0.05)
    print(f"Listening for Forza telemetry on UDP port {UDP_PORT}...")
    print("Start Forza Horizon 6 and enable Data Out (Settings > HUD & Gameplay)")
    print("Press Ctrl+C to quit.\n")

    blink_state       = True
    last_blink_toggle = time.time()
    limiter_since     = None
    limiter_active    = False

    try:
        while True:
            now = time.time()

            blink_interval = 1.0 / (LIMITER_HZ if limiter_active else BLINK_HZ)
            if now - last_blink_toggle >= blink_interval:
                blink_state = not blink_state
                last_blink_toggle = now

            try:
                data, _ = sock.recvfrom(4096)
            except socket.timeout:
                continue

            current_rpm, max_rpm, idle_rpm = parse_forza_packet(data)
            if current_rpm is None:
                continue

            usable = max_rpm - idle_rpm
            ratio  = max(0.0, min(1.0, (current_rpm - idle_rpm) / usable if usable > 0 else 0))

            # Rev limiter detection: RPM sustained at ceiling for LIMITER_HOLD_SECS
            at_limiter = (current_rpm / max_rpm) >= LIMITER_RATIO
            if at_limiter:
                if limiter_since is None:
                    limiter_since = now
                limiter_active = (now - limiter_since) >= LIMITER_HOLD_SECS
            else:
                limiter_since  = None
                limiter_active = False

            mask1, mask2 = calculate_led_mask(ratio, blink_state, limiter_active)
            send_leds(wheel, mask1, mask2)

            total_on = bin(mask1).count("1") + bin(mask2).count("1")
            bar    = "█" * total_on + "░" * (6 - total_on)
            status = " !! LIMITER" if limiter_active else ""
            print(f"\r  RPM: {current_rpm:6.0f} / {max_rpm:6.0f}  ({ratio*100:4.1f}%)  [{bar}]{status}    ", end="")

    except KeyboardInterrupt:
        print("\n\nExiting...")
    finally:
        send_leds(wheel, 0x00, 0x00)
        wheel.close()
        sock.close()


if __name__ == "__main__":
    main()
