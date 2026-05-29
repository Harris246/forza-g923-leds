"""
Diagnostic tool: prints UDP packet size and live RPM values from Forza.
Run with the main script CLOSED (same port cannot be used twice).
"""
import socket
import struct

UDP_PORT        = 5607
FORZA_SLED_FMT  = "<iIffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff"
FORZA_SLED_SIZE = struct.calcsize(FORZA_SLED_FMT)

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.bind(("127.0.0.1", UDP_PORT))
sock.settimeout(10)
print(f"Expected Sled packet size: {FORZA_SLED_SIZE} bytes")
print("Waiting for packets... (accelerate in Forza, Ctrl+C to quit)\n")

packet_logged = False
try:
    while True:
        try:
            data, _ = sock.recvfrom(4096)
            if not packet_logged:
                print(f">>> Actual packet size received: {len(data)} bytes")
                packet_logged = True

            if len(data) >= FORZA_SLED_SIZE:
                fields      = struct.unpack_from(FORZA_SLED_FMT, data)
                max_rpm     = fields[2]
                idle_rpm    = fields[3]
                current_rpm = fields[4]
                ratio = ((current_rpm - idle_rpm) / (max_rpm - idle_rpm) * 100
                         if (max_rpm - idle_rpm) > 0 else 0)
                print(f"\r  RPM: {current_rpm:6.0f} / {max_rpm:6.0f}  idle: {idle_rpm:.0f}  ({ratio:5.1f}%)", end="")
            else:
                print(f"  Packet too short: {len(data)} bytes")
        except socket.timeout:
            print("\nTimeout: no packets received. Check UDP settings in Forza.")
            break
except KeyboardInterrupt:
    print("\nClosed.")
finally:
    sock.close()
