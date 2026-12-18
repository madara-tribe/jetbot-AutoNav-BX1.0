#!/usr/bin/env python3
import math
from typing import Optional, Tuple

import rclpy
import rclpy.time
from geometry_msgs.msg import TransformStamped, Twist
from nav_msgs.msg import Odometry
from rclpy.duration import Duration
from rclpy.node import Node
from tf2_ros import TransformBroadcaster


def yaw_to_quat(yaw: float) -> Tuple[float, float, float, float]:
    """yaw角（rad）からクォータニオン (qx, qy, qz, qw) を返す。roll=pitch=0固定。"""
    # [変更点4] 戻り値の型アノテーションを追加
    half = yaw * 0.5
    return (0.0, 0.0, math.sin(half), math.cos(half))


class OpenLoopOdom(Node):
    """
    Very simple open-loop odometry:
    Integrates last received cmd_vel (v, w) to produce:
      - nav_msgs/Odometry on /odom (configurable)
      - TF odom -> base_link (configurable)

    This is NOT accurate; it's only to satisfy SLAM prerequisites
    when you don't have wheel encoders.
    """

    def __init__(self) -> None:
        super().__init__("openloop_odom_node")

        self.declare_parameter("cmd_vel_topic", "/cmd_vel")
        self.declare_parameter("odom_topic", "/odom")
        self.declare_parameter("odom_frame", "odom")
        self.declare_parameter("base_frame", "base_link")
        self.declare_parameter("publish_tf", True)
        self.declare_parameter("update_rate_hz", 30.0)
        self.declare_parameter("cmd_timeout_sec", 0.5)

        # Scale factors to roughly match real-world motion.
        # This node integrates cmd_vel (open-loop), so these scales are
        # a pragmatic way to reduce gross distance/turn-rate mismatch.
        # Example: if you command 0.1 m/s for 2s (0.20m) but /odom increases
        # ~1.19m, set linear_scale ≈ 0.20/1.19 ≈ 0.17.
        self.declare_parameter("linear_scale", 1.0)
        self.declare_parameter("angular_scale", 1.0)

        self.cmd_vel_topic: str = self.get_parameter("cmd_vel_topic").value
        self.odom_topic: str = self.get_parameter("odom_topic").value
        self.odom_frame: str = self.get_parameter("odom_frame").value
        self.base_frame: str = self.get_parameter("base_frame").value
        self.publish_tf: bool = bool(self.get_parameter("publish_tf").value)
        self.update_rate_hz: float = float(self.get_parameter("update_rate_hz").value)
        self.cmd_timeout: Duration = Duration(
            seconds=float(self.get_parameter("cmd_timeout_sec").value)
        )
        self.linear_scale: float = float(self.get_parameter("linear_scale").value)
        self.angular_scale: float = float(self.get_parameter("angular_scale").value)

        self._tfb = TransformBroadcaster(self) if self.publish_tf else None
        self._odom_pub = self.create_publisher(Odometry, self.odom_topic, 10)
        self._cmd_sub = self.create_subscription(
            Twist, self.cmd_vel_topic, self._on_cmd, 10
        )

        # ---- 状態変数 ----
        self._x: float = 0.0
        self._y: float = 0.0
        self._yaw: float = 0.0

        self._v: float = 0.0
        self._w: float = 0.0
        self._last_cmd_time: Optional[rclpy.time.Time] = None

        # [変更点1] None で初期化し、クロック安定前の呼び出しを回避
        self._last_update_time: Optional[rclpy.time.Time] = None

        period = 1.0 / max(self.update_rate_hz, 1e-3)
        self._timer = self.create_timer(period, self._update)

        self.get_logger().info(
            f"OpenLoopOdom started: cmd_vel={self.cmd_vel_topic}, "
            f"odom={self.odom_topic}, "
            f"frames: {self.odom_frame}->{self.base_frame}, "
            f"rate={self.update_rate_hz}Hz, "
            f"timeout={self.cmd_timeout.nanoseconds / 1e9:.2f}s, "
            f"publish_tf={self.publish_tf}, "
            f"linear_scale={self.linear_scale:.3f}, "
            f"angular_scale={self.angular_scale:.3f}"
        )

    def _on_cmd(self, msg: Twist) -> None:
        # [変更点5] 引数に型アノテーションを追加
        self._v = float(msg.linear.x)
        self._w = float(msg.angular.z)
        self._last_cmd_time = self.get_clock().now()

    def _update(self) -> None:
        now = self.get_clock().now()

        # [変更点1] 初回呼び出しはdtが計算できないためスキップ
        if self._last_update_time is None:
            self._last_update_time = now
            return

        dt = (now - self._last_update_time).nanoseconds / 1e9
        if dt <= 0.0:
            return
        self._last_update_time = now

        # コマンドが古ければ速度ゼロとして積分
        if (
            self._last_cmd_time is None
            or (now - self._last_cmd_time) > self.cmd_timeout
        ):
            v = 0.0
            w = 0.0
        else:
            v = self._v * self.linear_scale
            w = self._w * self.angular_scale

        # [変更点2] 中点法（midpoint integration）でポーズ積分
        #   修正前: yaw更新後の角度でx,yを積分 → 向きがずれる
        #   修正後: 更新前後の中点yawでx,yを積分 → より正確な軌跡
        yaw_prev = self._yaw
        self._yaw += w * dt
        self._yaw = math.atan2(math.sin(self._yaw), math.cos(self._yaw))  # 正規化
        yaw_mid = yaw_prev + w * dt * 0.5
        self._x += v * math.cos(yaw_mid) * dt
        self._y += v * math.sin(yaw_mid) * dt

        # ---- Odometry メッセージ構築 ----
        odom = Odometry()
        odom.header.stamp = now.to_msg()
        odom.header.frame_id = self.odom_frame
        odom.child_frame_id = self.base_frame

        odom.pose.pose.position.x = self._x
        odom.pose.pose.position.y = self._y
        odom.pose.pose.position.z = 0.0
        qx, qy, qz, qw = yaw_to_quat(self._yaw)
        odom.pose.pose.orientation.x = qx
        odom.pose.pose.orientation.y = qy
        odom.pose.pose.orientation.z = qz
        odom.pose.pose.orientation.w = qw

        # [変更点3] 共分散を設定（ゼロのままだとEKFがIMUを無視する）
        #   open-loop なので大きめの値（不確かさが高い）を設定
        P = odom.pose.covariance
        P[0] = 0.1  # x    [m²]
        P[7] = 0.1  # y    [m²]
        P[14] = 1e6  # z    (2Dモードでは使わない)
        P[21] = 1e6  # roll (2Dモードでは使わない)
        P[28] = 1e6  # pitch(2Dモードでは使わない)
        P[35] = 0.05  # yaw  [rad²]

        odom.twist.twist.linear.x = v
        odom.twist.twist.angular.z = w

        T = odom.twist.covariance
        T[0] = 0.05  # vx   [m²/s²]
        T[7] = 1e6  # vy   (2Dモードでは使わない)
        T[14] = 1e6  # vz   (2Dモードでは使わない)
        T[21] = 1e6  # vroll(2Dモードでは使わない)
        T[28] = 1e6  # vpitch(2Dモードでは使わない)
        T[35] = 0.02  # wz   [rad²/s²]

        self._odom_pub.publish(odom)

        # ---- TF ブロードキャスト ----
        if self._tfb is not None:
            t = TransformStamped()
            t.header.stamp = odom.header.stamp
            t.header.frame_id = self.odom_frame
            t.child_frame_id = self.base_frame
            t.transform.translation.x = self._x
            t.transform.translation.y = self._y
            t.transform.translation.z = 0.0
            t.transform.rotation.x = qx
            t.transform.rotation.y = qy
            t.transform.rotation.z = qz
            t.transform.rotation.w = qw
            self._tfb.sendTransform(t)


def main() -> None:
    rclpy.init()
    node = OpenLoopOdom()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    node.destroy_node()
    rclpy.shutdown()


if __name__ == "__main__":
    main()
