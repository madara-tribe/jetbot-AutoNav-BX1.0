#!/usr/bin/env python3
"""
I2C bus scanner using smbus2 (ioctl direct access).
Avoids busio.I2C.try_lock() hang on Jetson Nano inside Docker.
"""

import smbus2

BUS = 1  # /dev/i2c-1

print(f"Scanning I2C bus {BUS} (/dev/i2c-{BUS})...")

try:
    bus = smbus2.SMBus(BUS)
except FileNotFoundError:
    print(f"[ERROR] /dev/i2c-{BUS} not found. Check --device /dev/i2c-{BUS} in run.sh")
    raise

found = []
for addr in range(0x03, 0x78):
    try:
        bus.read_byte(addr)
        found.append(addr)
    except OSError:
        pass

bus.close()

if found:
    print("Found I2C devices:", [f"0x{a:02X}" for a in found])
else:
    print("[WARN] No I2C devices found on bus", BUS)
