#!/usr/bin/env python3
from typing import Optional

import rclpy
import rclpy.time
from geometry_msgs.msg import Twist
from rclpy.node import Node

# [変更点6] _import_error をモジュールレベルで明示的に None 初期化
#   修正前: except ブロックでのみ定義されるため、import 成功時は未定義変数になりうる
#   修正後: 常に定義済みの状態を保証する
_import_error: Optional[Exception] = None

try:
    from jetbot import Robot
except Exception as e:
    Robot = None
    _import_error = e


def clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))


def apply_deadband(x: float, deadband: float) -> float:
    return 0.0 if abs(x) < deadband else x


class JetbotBaseNode(Node):
    """Minimal /cmd_vel -> JetBot motor driver.

    Notes
    - This node assumes cmd_vel inputs are *normalized* in [-1, +1] by default.
      If you prefer using m/s and rad/s, set linear_scale/angular_scale accordingly.
    - Use min_pwm to avoid "buzzing but not moving" when PWM is below static friction.
    """

    def __init__(self) -> None:
        # [変更点5] 戻り値型アノテーションを追加
        super().__init__("jetbot_base_node")

        # --- parameters ---
        self.declare_parameter("cmd_vel_topic", "/cmd_vel")
        self.declare_parameter("max_pwm", 0.40)  # 0.0..1.0
        self.declare_parameter(
            "min_pwm", 0.00
        )  # 0.0..max_pwm (static-friction compensation)
        self.declare_parameter("turn_gain", 0.60)  # yaw effect (bigger => turns more)
        self.declare_parameter("timeout_sec", 0.5)  # stop if cmd_vel not received
        self.declare_parameter("invert_left", False)
        self.declare_parameter("invert_right", False)

        # cmd scaling (useful if your cmd_vel is in m/s, rad/s)
        self.declare_parameter("linear_scale", 1.0)  # v_norm = v * linear_scale
        self.declare_parameter("angular_scale", 1.0)  # w_norm = w * angular_scale

        # small-noise suppression
        self.declare_parameter("deadband_linear", 0.0)
        self.declare_parameter("deadband_angular", 0.0)

        topic: str = str(self.get_parameter("cmd_vel_topic").value)
        self.max_pwm: float = float(self.get_parameter("max_pwm").value)
        self.min_pwm: float = float(self.get_parameter("min_pwm").value)
        self.turn_gain: float = float(self.get_parameter("turn_gain").value)
        self.timeout_sec: float = float(self.get_parameter("timeout_sec").value)
        self.inv_l: bool = bool(self.get_parameter("invert_left").value)
        self.inv_r: bool = bool(self.get_parameter("invert_right").value)
        self.linear_scale: float = float(self.get_parameter("linear_scale").value)
        self.angular_scale: float = float(self.get_parameter("angular_scale").value)
        self.deadband_linear: float = float(self.get_parameter("deadband_linear").value)
        self.deadband_angular: float = float(
            self.get_parameter("deadband_angular").value
        )

        # basic parameter sanity
        self.max_pwm = clamp(self.max_pwm, 0.0, 1.0)
        self.min_pwm = clamp(self.min_pwm, 0.0, self.max_pwm)
        self.turn_gain = max(0.0, self.turn_gain)
        self.timeout_sec = max(0.0, self.timeout_sec)

        # [変更点2] Robot import 失敗時に fatal ログを出してから raise
        #   修正前: ROSログに記録されずエラー原因が追いにくかった
        #   修正後: ros2 log でも確認できる
        if Robot is None:
            self.get_logger().fatal(
                f"jetbot.Robot import failed: {_import_error}. "
                "Check that the jetbot package is installed inside the container."
            )
            raise RuntimeError(f"Failed to import jetbot.Robot: {_import_error}")

        self.get_logger().info("Creating Robot()...")
        self.robot = Robot()
        self.get_logger().info("Robot ready.")

        # [変更点1] last_cmd_time を ROS クロックで管理し、None 初期化に変更
        #   修正前: time.monotonic() (wall time) を使っており ROS クロックと混在していた
        #   修正後: ROSクロックに統一。None = 「まだコマンドを受け取っていない」を明示
        self._last_cmd_time: Optional[rclpy.time.Time] = None
        self.last_left: float = 0.0
        self.last_right: float = 0.0

        self.sub = self.create_subscription(Twist, topic, self._on_cmd_vel, 10)

        # watchdog (20Hz)
        self.timer = self.create_timer(0.05, self._watchdog)

        self.get_logger().info(
            f"Subscribed: {topic}, max_pwm={self.max_pwm}, min_pwm={self.min_pwm}, "
            f"turn_gain={self.turn_gain}, timeout={self.timeout_sec}s"
        )

    def _set_motors(self, left: float, right: float) -> None:
        if self.inv_l:
            left = -left
        if self.inv_r:
            right = -right

        # JetBot API compatibility
        if hasattr(self.robot, "set_motors"):
            self.robot.set_motors(left, right)
        else:
            self.robot.left_motor.value = left
            self.robot.right_motor.value = right

        self.last_left = left
        self.last_right = right

    def _stop(self) -> None:
        if hasattr(self.robot, "stop"):
            self.robot.stop()
        else:
            self._set_motors(0.0, 0.0)

    def _apply_min_pwm(self, pwm: float) -> float:
        if self.min_pwm <= 0.0:
            return pwm
        if abs(pwm) < 1e-6:
            return 0.0
        if abs(pwm) < self.min_pwm:
            return self.min_pwm if pwm > 0.0 else -self.min_pwm
        return pwm

    def _on_cmd_vel(self, msg: Twist) -> None:
        # [変更点1] time.monotonic() → ROSクロックに統一
        self._last_cmd_time = self.get_clock().now()

        v = float(msg.linear.x)
        w = float(msg.angular.z)

        # scale to normalized domain
        v = v * self.linear_scale
        w = w * self.angular_scale

        # deadband (optional)
        v = apply_deadband(v, self.deadband_linear)
        w = apply_deadband(w, self.deadband_angular)

        # v,w -> left/right normalized [-1,1]
        left_n = clamp(v - self.turn_gain * w, -1.0, 1.0)
        right_n = clamp(v + self.turn_gain * w, -1.0, 1.0)

        left_pwm = left_n * self.max_pwm
        right_pwm = right_n * self.max_pwm

        # compensate static friction (optional)
        left_pwm = self._apply_min_pwm(left_pwm)
        right_pwm = self._apply_min_pwm(right_pwm)

        self._set_motors(left_pwm, right_pwm)

    def _watchdog(self) -> None:
        if self.timeout_sec <= 0.0:
            return

        # [変更点1] None チェックを追加（まだコマンドを受け取っていない場合はスキップ）
        if self._last_cmd_time is None:
            return

        elapsed = (self.get_clock().now() - self._last_cmd_time).nanoseconds / 1e9
        if elapsed > self.timeout_sec:
            if abs(self.last_left) > 1e-3 or abs(self.last_right) > 1e-3:
                # [変更点4] warn() → warning()（rclpy の非推奨API修正）
                self.get_logger().warning("cmd_vel timeout -> stop")
                self._stop()
                self.last_left = 0.0
                self.last_right = 0.0


def main() -> None:
    # [変更点5] 戻り値型アノテーションを追加
    rclpy.init()
    # [変更点7] NameErrorバグ修正: node を None 初期化してから構築する
    #   修正前: node = JetbotBaseNode() が例外を投げると finally 内で
    #           node が未定義のまま node._stop() が呼ばれ NameError になる
    #           (Robot importエラー・I2C失敗など __init__ 内の例外で必ず再現)
    #   修正後: node を None で初期化し、finally 内で None チェックを行う
    node: Optional[JetbotBaseNode] = None
    try:
        node = JetbotBaseNode()
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        if node is not None:
            # [変更点3] _stop() の例外をサイレント無視せずログに残す
            #   修正前: except Exception: pass → モーターが停止しないまま終了する可能性
            #   修正後: エラーをログに出力してから続行
            try:
                node._stop()
            except Exception as e:
                node.get_logger().error(f"Failed to stop motors on shutdown: {e}")
            node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
