"""
bx_bringup.launch.py


JetBot の全センサー・ノードを一括起動するトップレベル launchファイル。
設定は bx_bringup.yaml に集約されており、このファイルを編集するだけで
全ノードのパラメータを変更できる。

Usage:
  ros2 launch jetbot_bringup bx_bringup.launch.py
  ros2 launch jetbot_bringup bx_bringup.launch.py bringup_yaml:=/path/to/custom.yaml
"""

import os
from typing import Any, Dict, List

import yaml
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import (
    DeclareLaunchArgument,
    ExecuteProcess,
    IncludeLaunchDescription,
    OpaqueFunction,
    TimerAction,
)
from launch.conditions import IfCondition
from launch.launch_context import LaunchContext
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node

# ---------------------------------------------------------------------------
# ヘルパー関数
# ---------------------------------------------------------------------------


def _load_yaml(path: str) -> Dict[str, Any]:
    #          (launch context がないため print を使用)
    try:
        with open(path, "r") as f:
            return yaml.safe_load(f) or {}
    except FileNotFoundError:
        print(f"[bx_bringup] WARNING: YAML not found: {path}")
        return {}
    except Exception as e:
        print(f"[bx_bringup] WARNING: Failed to load YAML '{path}': {e}")
        return {}


def _get(dct: Dict[str, Any], keys: List[str], default: Any) -> Any:
    cur = dct
    for k in keys:
        if not isinstance(cur, dict) or k not in cur:
            return default
        cur = cur[k]
    return cur


def _as_str(v: Any) -> str:
    return "" if v is None else str(v)


def _as_bool_str(v: Any, default: bool = False) -> str:
    if v is None:
        v = default
    return "true" if bool(v) else "false"


def _as_int(v: Any, default: int = 0) -> int:
    try:
        return int(v) if v is not None else default
    except (ValueError, TypeError):
        return default


def _as_float(v: Any, default: float = 0.0) -> float:
    try:
        return float(v) if v is not None else default
    except (ValueError, TypeError):
        return default


def _resolve_config(name: str, share_dir: str, default_name: str) -> str:
    if not name:
        return os.path.join(share_dir, "config", default_name)
    if os.path.isabs(name):
        return name
    return os.path.join(share_dir, "config", name)


# ---------------------------------------------------------------------------
# メイン launch 生成
# ---------------------------------------------------------------------------


def _make_launch(context: LaunchContext, *args, **kwargs) -> List[Any]:
    bringup_yaml_path = LaunchConfiguration("bringup_yaml").perform(context)
    bringup = _load_yaml(bringup_yaml_path)

    base_share = get_package_share_directory("jetbot_base")
    imu_share = get_package_share_directory("bno085_imu")
    lidar_share = get_package_share_directory("rplidar_ros")
    bringup_share = get_package_share_directory("jetbot_bringup")

    # --- jetbot_base ---
    base_params_file = _resolve_config(
        _get(bringup, ["jetbot_base", "params_file"], ""),
        base_share,
        "jetbot_base.yaml",
    )
    base_launch = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(base_share, "launch", "jetbot_base.launch.py")
        ),
        launch_arguments={"params_file": base_params_file}.items(),
    )

    # --- IMU (bno085_imu) ---
    imu_parent = _as_str(_get(bringup, ["imu", "parent_frame"], "base_link"))
    imu_child = _as_str(_get(bringup, ["imu", "child_frame"], "imu_link"))

    imu_params_file = _resolve_config(
        _get(bringup, ["imu", "params_file"], ""),
        imu_share,
        "bno085_imu.yaml",
    )
    imu_launch = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(imu_share, "launch", "imu_with_tf.launch.py")
        ),
        launch_arguments={
            "x": _as_str(_get(bringup, ["imu", "x"], 0.05)),
            "y": _as_str(_get(bringup, ["imu", "y"], 0.0)),
            "z": _as_str(_get(bringup, ["imu", "z"], 0.03)),
            "roll": _as_str(_get(bringup, ["imu", "roll"], 0.0)),
            "pitch": _as_str(_get(bringup, ["imu", "pitch"], 0.0)),
            "yaw": _as_str(_get(bringup, ["imu", "yaw"], 0.0)),
            "parent_frame": imu_parent,
            "child_frame": imu_child,
            "params_file": imu_params_file,
        }.items(),
    )

    # --- カメラ (v4l2_camera) ---
    cam_frame = _as_str(_get(bringup, ["camera", "frame_id"], "camera_link"))
    camera_node = Node(
        package="v4l2_camera",
        executable="v4l2_camera_node",
        name="v4l2_camera_node",
        output="screen",
        parameters=[
            {
                "video_device": _as_str(
                    _get(bringup, ["camera", "video_device"], "/dev/video0")
                ),
                "pixel_format": _as_str(
                    _get(bringup, ["camera", "pixel_format"], "YUYV")
                ),
                "output_encoding": _as_str(
                    _get(bringup, ["camera", "output_encoding"], "rgb8")
                ),
                "image_width": _as_int(_get(bringup, ["camera", "image_width"], 640)),
                "image_height": _as_int(_get(bringup, ["camera", "image_height"], 480)),
                "camera_frame_id": cam_frame,
            }
        ],
    )

    cam_parent = _as_str(_get(bringup, ["camera", "parent_frame"], "base_link"))
    cam_child = _as_str(_get(bringup, ["camera", "child_frame"], cam_frame))
    camera_static_tf = Node(
        package="tf2_ros",
        executable="static_transform_publisher",
        name="camera_static_tf",
        output="screen",
        arguments=[
            "--x",
            _as_str(_get(bringup, ["camera", "tf_x"], 0.10)),
            "--y",
            _as_str(_get(bringup, ["camera", "tf_y"], 0.0)),
            "--z",
            _as_str(_get(bringup, ["camera", "tf_z"], 0.10)),
            "--roll",
            _as_str(_get(bringup, ["camera", "tf_roll"], 0.0)),
            "--pitch",
            _as_str(_get(bringup, ["camera", "tf_pitch"], 0.0)),
            "--yaw",
            _as_str(_get(bringup, ["camera", "tf_yaw"], 0.0)),
            "--frame-id",
            cam_parent,
            "--child-frame-id",
            cam_child,
        ],
    )

    # --- LiDAR (rplidar_ros) ---
    enable_lidar = _get(bringup, ["lidar", "enable"], True)
    lidar_serial = _as_str(_get(bringup, ["lidar", "serial_port"], "/dev/ttyLIDAR"))
    lidar_frame_id = _as_str(_get(bringup, ["lidar", "frame_id"], "laser"))
    lidar_cond = IfCondition(_as_bool_str(enable_lidar, True))  # 3箇所で共有

    rplidar_launch = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(lidar_share, "launch", "rplidar_a1_launch.py")
        ),
        condition=lidar_cond,
        launch_arguments={
            "serial_port": lidar_serial,
            "frame_id": lidar_frame_id,
        }.items(),
    )

    # rplidar_ros によっては /start_motor サービス呼び出しが必要
    lidar_start_motor = TimerAction(
        period=3.0,
        actions=[
            ExecuteProcess(
                condition=lidar_cond,
                cmd=[
                    "bash",
                    "-lc",
                    "ros2 service call /start_motor std_srvs/srv/Empty '{}' || true",
                ],
                output="screen",
            )
        ],
    )

    lidar_parent = _as_str(_get(bringup, ["lidar", "parent_frame"], "base_link"))
    lidar_child = _as_str(_get(bringup, ["lidar", "child_frame"], lidar_frame_id))
    lidar_static_tf = Node(
        package="tf2_ros",
        executable="static_transform_publisher",
        name="lidar_static_tf",
        output="screen",
        condition=lidar_cond,
        arguments=[
            "--x",
            _as_str(_get(bringup, ["lidar", "tf_x"], 0.08)),
            "--y",
            _as_str(_get(bringup, ["lidar", "tf_y"], 0.0)),
            "--z",
            _as_str(_get(bringup, ["lidar", "tf_z"], 0.12)),
            "--roll",
            _as_str(_get(bringup, ["lidar", "tf_roll"], 0.0)),
            "--pitch",
            _as_str(_get(bringup, ["lidar", "tf_pitch"], 0.0)),
            "--yaw",
            _as_str(_get(bringup, ["lidar", "tf_yaw"], 0.0)),
            "--frame-id",
            lidar_parent,
            "--child-frame-id",
            lidar_child,
        ],
    )

    # --- Open-loop odom ---
    enable_openloop = _get(bringup, ["openloop_odom", "enable"], True)
    openloop_node = Node(
        package="jetbot_bringup",
        executable="openloop_odom",
        name="openloop_odom_node",
        output="screen",
        condition=IfCondition(_as_bool_str(enable_openloop, True)),
        parameters=[
            {
                "cmd_vel_topic": _as_str(
                    _get(bringup, ["openloop_odom", "cmd_vel_topic"], "/cmd_vel")
                ),
                "odom_topic": _as_str(
                    _get(bringup, ["openloop_odom", "odom_topic"], "/odom")
                ),
                "odom_frame": _as_str(
                    _get(bringup, ["openloop_odom", "odom_frame"], "odom")
                ),
                "base_frame": _as_str(
                    _get(bringup, ["openloop_odom", "base_frame"], "base_link")
                ),
                "publish_tf": bool(
                    _get(bringup, ["openloop_odom", "publish_tf"], True)
                ),
                "update_rate_hz": _as_float(
                    _get(bringup, ["openloop_odom", "update_rate_hz"], 30.0)
                ),
                "cmd_timeout_sec": _as_float(
                    _get(bringup, ["openloop_odom", "cmd_timeout_sec"], 0.5)
                ),
                "linear_scale": _as_float(
                    _get(bringup, ["openloop_odom", "linear_scale"], 1.0)
                ),
                "angular_scale": _as_float(
                    _get(bringup, ["openloop_odom", "angular_scale"], 1.0)
                ),
            }
        ],
    )

    # --- EKF (robot_localization) ---
    enable_ekf = _get(bringup, ["ekf", "enable"], False)
    ekf_params_file = _resolve_config(
        _get(bringup, ["ekf", "params_file"], ""),
        bringup_share,
        "ekf.yaml",
    )
    ekf_node = Node(
        package="robot_localization",
        executable="ekf_node",
        name="ekf_filter_node",
        output="screen",
        condition=IfCondition(_as_bool_str(enable_ekf, False)),
        parameters=[ekf_params_file],
    )

    # --- SLAM Toolbox ---
    slam_share = get_package_share_directory("slam_toolbox")
    enable_slam = _get(bringup, ["slam_toolbox", "enable"], False)
    slam_params_file = _resolve_config(
        _get(bringup, ["slam_toolbox", "params_file"], ""),
        bringup_share,
        "slam_params.yaml",
    )
    # [fix] TimerAction: EKF が odom->base_link TF を出し始めるまで 5 秒待つ
    # slam_toolbox が起動直後に "Failed to compute odom pose" を連発するのを防ぐ
    slam_launch = TimerAction(
        period=5.0,
        actions=[
            IncludeLaunchDescription(
                PythonLaunchDescriptionSource(
                    os.path.join(slam_share, "launch", "online_async_launch.py")
                ),
                condition=IfCondition(_as_bool_str(enable_slam, False)),
                launch_arguments={"slam_params_file": slam_params_file}.items(),
            )
        ],
    )

    return [
        base_launch,
        imu_launch,
        camera_node,
        camera_static_tf,
        rplidar_launch,
        lidar_start_motor,
        lidar_static_tf,
        openloop_node,
        ekf_node,
        slam_launch,
    ]


def generate_launch_description() -> LaunchDescription:
    bringup_share = get_package_share_directory("jetbot_bringup")
    default_bringup_yaml = os.path.join(bringup_share, "config", "bx_bringup.yaml")

    return LaunchDescription(
        [
            DeclareLaunchArgument(
                "bringup_yaml",
                default_value=default_bringup_yaml,
                description="Full path to the bringup YAML configuration file.",
            ),
            OpaqueFunction(function=_make_launch),
        ]
    )
