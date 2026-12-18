#!/usr/bin/env python3
"""
BNO085 詳細テストスクリプト (smbus2ベース)
busio.I2C.try_lock() のハング問題を回避するため、
smbus2 を busio.I2C の代替ラッパーとして使用。

必要なライブラリ:
  pip3 install smbus2 adafruit-circuitpython-bno08x
"""

import math
import time

import smbus2
from adafruit_bno08x import (
    BNO_REPORT_ACCELEROMETER,
    BNO_REPORT_GYROSCOPE,
    BNO_REPORT_MAGNETOMETER,
    BNO_REPORT_ROTATION_VECTOR,
)
from adafruit_bno08x.i2c import BNO08X_I2C

try:
    from adafruit_bno08x import BNO_REPORT_GAME_ROTATION_VECTOR

    HAVE_GAME = True
except ImportError:
    HAVE_GAME = False

BNO_ADDR = 0x4A
I2C_BUS = 1  # /dev/i2c-1


# ============================================================
# busio.I2C の代替ラッパー (smbus2 ベース)
# adafruit_bus_device が要求するインターフェースを実装
# ============================================================
class SMBus2I2C:
    def __init__(self, bus_num: int = 1):
        self._bus = smbus2.SMBus(bus_num)
        self._locked = False

    def try_lock(self) -> bool:
        if not self._locked:
            self._locked = True
            return True
        return False

    def unlock(self):
        self._locked = False

    def scan(self):
        found = []
        for addr in range(0x03, 0x78):
            try:
                self._bus.read_byte(addr)
                found.append(addr)
            except OSError:
                pass
        return found

    def writeto(self, addr, buf, *, start=0, end=None):
        end = len(buf) if end is None else end
        msg = smbus2.i2c_msg.write(addr, list(buf[start:end]))
        self._bus.i2c_rdwr(msg)

    def readfrom_into(self, addr, buf, *, start=0, end=None):
        end = len(buf) if end is None else end
        msg = smbus2.i2c_msg.read(addr, end - start)
        self._bus.i2c_rdwr(msg)
        for i, byte in enumerate(msg):
            buf[start + i] = byte

    def writeto_then_readfrom(
        self,
        addr,
        out_buf,
        in_buf,
        *,
        out_start=0,
        out_end=None,
        in_start=0,
        in_end=None,
    ):
        out_end = len(out_buf) if out_end is None else out_end
        in_end = len(in_buf) if in_end is None else in_end
        w_msg = smbus2.i2c_msg.write(addr, list(out_buf[out_start:out_end]))
        r_msg = smbus2.i2c_msg.read(addr, in_end - in_start)
        self._bus.i2c_rdwr(w_msg, r_msg)
        for i, byte in enumerate(r_msg):
            in_buf[in_start + i] = byte

    def deinit(self):
        self._bus.close()


# ============================================================
# Quaternion → Euler 変換
# ============================================================
def quat_to_euler_deg(qi, qj, qk, qr):
    """(i, j, k, real) = (x, y, z, w)  →  roll/pitch/yaw [deg]"""
    x, y, z, w = qi, qj, qk, qr
    roll = math.degrees(math.atan2(2 * (w * x + y * z), 1 - 2 * (x * x + y * y)))
    pitch = math.degrees(math.asin(max(-1.0, min(1.0, 2 * (w * y - z * x)))))
    yaw = math.degrees(math.atan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z)))
    return roll, pitch, yaw


def main():
    i2c = SMBus2I2C(I2C_BUS)

    devs = i2c.scan()
    print("I2C devices found:", [hex(a) for a in devs])

    print(f"Initializing BNO085 at address 0x{BNO_ADDR:02X} ...")
    bno = BNO08X_I2C(i2c, address=BNO_ADDR)

    bno.enable_feature(BNO_REPORT_ACCELEROMETER)
    bno.enable_feature(BNO_REPORT_GYROSCOPE)
    bno.enable_feature(BNO_REPORT_MAGNETOMETER)
    bno.enable_feature(BNO_REPORT_ROTATION_VECTOR)
    if HAVE_GAME:
        bno.enable_feature(BNO_REPORT_GAME_ROTATION_VECTOR)

    print("BNO085 initialized. Reading data... (Ctrl+C to stop)\n")

    while True:
        time.sleep(0.1)

        ax, ay, az = bno.acceleration
        gx, gy, gz = bno.gyro
        mx, my, mz = bno.magnetic
        qi, qj, qk, qr = bno.quaternion

        a_norm = math.sqrt(ax * ax + ay * ay + az * az)
        roll, pitch, yaw = quat_to_euler_deg(qi, qj, qk, qr)

        print(f"Accel [m/s^2] : ({ax:7.3f}, {ay:7.3f}, {az:7.3f}) | |a|={a_norm:6.3f}")
        print(f"Gyro  [rad/s] : ({gx:7.3f}, {gy:7.3f}, {gz:7.3f})")
        print(f"Mag   [uT]    : ({mx:7.3f}, {my:7.3f}, {mz:7.3f})")
        print(f"Quat (i,j,k,r): ({qi:7.3f}, {qj:7.3f}, {qk:7.3f}, {qr:7.3f})")
        print(f"Euler [deg]   : roll={roll:7.2f} pitch={pitch:7.2f} yaw={yaw:7.2f}")

        if HAVE_GAME and bno.game_quaternion is not None:
            gi, gj, gk, gr = bno.game_quaternion
            g_roll, g_pitch, g_yaw = quat_to_euler_deg(gi, gj, gk, gr)
            print(
                f"GameEuler[deg]: roll={g_roll:7.2f} pitch={g_pitch:7.2f} "
                f"yaw={g_yaw:7.2f} (no mag correction)"
            )

        try:
            print("calibration_status:", bno.calibration_status)
        except Exception:
            pass
        try:
            print("stability:", bno.stability_classification)
        except Exception:
            pass

        print("-" * 60)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nStopped by user.")
