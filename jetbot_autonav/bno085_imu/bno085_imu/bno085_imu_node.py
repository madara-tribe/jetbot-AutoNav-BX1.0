#!/usr/bin/env python3
"""
BNO085 IMU Node (smbus2ベース)
busio.I2C / adafruit-blinka を排除し、smbus2 で直接 /dev/i2c-1 にアクセスする。
Jetson Nano + Docker 環境での try_lock() ハング問題を根本解決。
"""

from typing import List, Optional

import rclpy
import smbus2
from adafruit_bno08x import (
    BNO_REPORT_ACCELEROMETER,
    BNO_REPORT_GYROSCOPE,
    BNO_REPORT_MAGNETOMETER,
    BNO_REPORT_ROTATION_VECTOR,
)
from adafruit_bno08x.i2c import BNO08X_I2C
from rclpy.node import Node
from sensor_msgs.msg import Imu, MagneticField

try:
    from adafruit_bno08x import BNO_REPORT_GAME_ROTATION_VECTOR

    HAVE_GAME = True
except Exception:
    HAVE_GAME = False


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

    def unlock(self) -> None:
        self._locked = False

    def scan(self) -> List[int]:
        found = []
        for addr in range(0x03, 0x78):
            try:
                self._bus.read_byte(addr)
                found.append(addr)
            except OSError:
                pass
        return found

    def writeto(
        self, addr: int, buf: bytes, *, start: int = 0, end: Optional[int] = None
    ) -> None:
        end = len(buf) if end is None else end
        msg = smbus2.i2c_msg.write(addr, list(buf[start:end]))
        self._bus.i2c_rdwr(msg)

    def readfrom_into(
        self, addr: int, buf: bytearray, *, start: int = 0, end: Optional[int] = None
    ) -> None:
        end = len(buf) if end is None else end
        msg = smbus2.i2c_msg.read(addr, end - start)
        self._bus.i2c_rdwr(msg)
        for i, byte in enumerate(msg):
            buf[start + i] = byte

    def writeto_then_readfrom(
        self,
        addr: int,
        out_buf: bytes,
        in_buf: bytearray,
        *,
        out_start: int = 0,
        out_end: Optional[int] = None,
        in_start: int = 0,
        in_end: Optional[int] = None,
    ) -> None:
        out_end = len(out_buf) if out_end is None else out_end
        in_end = len(in_buf) if in_end is None else in_end
        w_msg = smbus2.i2c_msg.write(addr, list(out_buf[out_start:out_end]))
        r_msg = smbus2.i2c_msg.read(addr, in_end - in_start)
        self._bus.i2c_rdwr(w_msg, r_msg)
        for i, byte in enumerate(r_msg):
            in_buf[in_start + i] = byte

    def deinit(self) -> None:
        self._bus.close()


# ============================================================
# 共分散デフォルト値
# ============================================================
_DEFAULT_ORI_COV: List[float] = [
    0.01,
    0.0,
    0.0,
    0.0,
    0.01,
    0.0,
    0.0,
    0.0,
    0.01,
]
_DEFAULT_GYR_COV: List[float] = [
    1e-4,
    0.0,
    0.0,
    0.0,
    1e-4,
    0.0,
    0.0,
    0.0,
    1e-4,
]
_DEFAULT_ACC_COV: List[float] = [
    0.1,
    0.0,
    0.0,
    0.0,
    0.1,
    0.0,
    0.0,
    0.0,
    0.1,
]
_DEFAULT_MAG_COV: List[float] = [
    1e-12,
    0.0,
    0.0,
    0.0,
    1e-12,
    0.0,
    0.0,
    0.0,
    1e-12,
]


def _cov3x3_from_list(vals: List[float]) -> List[float]:
    if vals is None:
        return [0.0] * 9
    if len(vals) != 9:
        raise ValueError("covariance must have 9 elements")
    return [float(x) for x in vals]


# ============================================================
# ROS2 Node
# ============================================================
class BNO085ImuNode(Node):
    def __init__(self) -> None:
        super().__init__("bno085_imu_node")

        # ---- Parameters ----
        self.declare_parameter("i2c_bus", 1)  # /dev/i2c-N
        self.declare_parameter("i2c_address", 0x4A)
        self.declare_parameter("frame_id", "imu_link")
        self.declare_parameter("topic_imu", "/imu/data")
        self.declare_parameter("topic_mag", "/imu/mag")
        self.declare_parameter("publish_mag", True)
        self.declare_parameter("publish_orientation", True)
        self.declare_parameter("use_game_quaternion", False)
        self.declare_parameter("rate_hz", 100.0)
        self.declare_parameter("orientation_covariance", _DEFAULT_ORI_COV)
        self.declare_parameter("angular_velocity_covariance", _DEFAULT_GYR_COV)
        self.declare_parameter("linear_acceleration_covariance", _DEFAULT_ACC_COV)
        self.declare_parameter("magnetic_field_covariance", _DEFAULT_MAG_COV)

        self.i2c_bus: int = int(self.get_parameter("i2c_bus").value)
        self.addr: int = int(self.get_parameter("i2c_address").value)
        self.frame_id: str = str(self.get_parameter("frame_id").value)
        self.topic_imu: str = str(self.get_parameter("topic_imu").value)
        self.topic_mag: str = str(self.get_parameter("topic_mag").value)
        self.publish_mag: bool = bool(self.get_parameter("publish_mag").value)
        self.publish_orientation: bool = bool(
            self.get_parameter("publish_orientation").value
        )
        self.use_game: bool = bool(self.get_parameter("use_game_quaternion").value)
        self.rate_hz: float = float(self.get_parameter("rate_hz").value)

        self.ori_cov: List[float] = _cov3x3_from_list(
            self.get_parameter("orientation_covariance").value
        )
        self.gyr_cov: List[float] = _cov3x3_from_list(
            self.get_parameter("angular_velocity_covariance").value
        )
        self.acc_cov: List[float] = _cov3x3_from_list(
            self.get_parameter("linear_acceleration_covariance").value
        )
        self.mag_cov: List[float] = _cov3x3_from_list(
            self.get_parameter("magnetic_field_covariance").value
        )

        if self.use_game and not HAVE_GAME:
            self.get_logger().warning(
                "use_game_quaternion=True but library has no GAME report. "
                "Falling back to normal quaternion."
            )
            self.use_game = False

        # ---- Publishers ----
        self.pub_imu = self.create_publisher(Imu, self.topic_imu, 10)
        self.pub_mag = (
            self.create_publisher(MagneticField, self.topic_mag, 10)
            if self.publish_mag
            else None
        )

        # ---- I2C init (smbus2 ベース、ロックなし) ----
        self.get_logger().info(f"Opening I2C bus {self.i2c_bus} via smbus2...")
        try:
            self.i2c = SMBus2I2C(self.i2c_bus)
        except FileNotFoundError:
            raise RuntimeError(
                f"/dev/i2c-{self.i2c_bus} not found. "
                "Check --device /dev/i2c-{self.i2c_bus} in run.sh"
            )

        devices = [hex(a) for a in self.i2c.scan()]
        self.get_logger().info(f"I2C devices: {devices}")

        # ---- BNO085 init ----
        self.get_logger().info(f"Initializing BNO085 @0x{self.addr:02X}")
        self.bno = BNO08X_I2C(self.i2c, address=self.addr)

        self.bno.enable_feature(BNO_REPORT_ACCELEROMETER)
        self.bno.enable_feature(BNO_REPORT_GYROSCOPE)
        self.bno.enable_feature(BNO_REPORT_ROTATION_VECTOR)
        if self.publish_mag:
            self.bno.enable_feature(BNO_REPORT_MAGNETOMETER)
        if self.use_game:
            self.bno.enable_feature(BNO_REPORT_GAME_ROTATION_VECTOR)

        period = 1.0 / max(1.0, self.rate_hz)
        self.timer = self.create_timer(period, self._tick)

        self.get_logger().info(
            f"Publishing {self.topic_imu} "
            f"(rate={self.rate_hz:.1f} Hz, frame_id={self.frame_id})"
        )

    def _tick(self) -> None:
        try:
            self._read_and_publish()
        except Exception as e:
            self.get_logger().warning(
                f"IMU read error (skipping frame): {e}",
                throttle_duration_sec=5.0,
            )

    def _read_and_publish(self) -> None:
        stamp = self.get_clock().now().to_msg()

        msg = Imu()
        msg.header.stamp = stamp
        msg.header.frame_id = self.frame_id

        # --- Orientation ---
        if self.publish_orientation:
            raw = None
            if self.use_game:
                raw = self.bno.game_quaternion
            if raw is None:
                raw = self.bno.quaternion
            qi, qj, qk, qr = raw
            msg.orientation.x = float(qi)
            msg.orientation.y = float(qj)
            msg.orientation.z = float(qk)
            msg.orientation.w = float(qr)
            msg.orientation_covariance = self.ori_cov
        else:
            msg.orientation_covariance[0] = -1.0

        # --- Angular velocity ---
        gx, gy, gz = self.bno.gyro
        msg.angular_velocity.x = float(gx)
        msg.angular_velocity.y = float(gy)
        msg.angular_velocity.z = float(gz)
        msg.angular_velocity_covariance = self.gyr_cov

        # --- Linear acceleration ---
        ax, ay, az = self.bno.acceleration
        msg.linear_acceleration.x = float(ax)
        msg.linear_acceleration.y = float(ay)
        msg.linear_acceleration.z = float(az)
        msg.linear_acceleration_covariance = self.acc_cov

        self.pub_imu.publish(msg)

        # --- Magnetic field ---
        if self.pub_mag is not None:
            mx, my, mz = self.bno.magnetic  # uT
            mag = MagneticField()
            mag.header.stamp = stamp
            mag.header.frame_id = self.frame_id
            mag.magnetic_field.x = float(mx) * 1e-6  # uT -> T
            mag.magnetic_field.y = float(my) * 1e-6
            mag.magnetic_field.z = float(mz) * 1e-6
            mag.magnetic_field_covariance = self.mag_cov
            self.pub_mag.publish(mag)


def main() -> None:
    rclpy.init()
    node: Optional[BNO085ImuNode] = None
    try:
        node = BNO085ImuNode()
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        if node is not None:
            node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
