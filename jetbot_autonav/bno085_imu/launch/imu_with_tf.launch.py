import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, OpaqueFunction
from launch.launch_context import LaunchContext
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def _make_nodes(context: LaunchContext, *args, **kwargs):
    """
    OpaqueFunction で params_file の空文字チェックを行い、
    空の場合はパッケージデフォルト YAML にフォールバックする。
    """
    params_file = LaunchConfiguration("params_file").perform(context)
    if not params_file:
        params_file = os.path.join(
            get_package_share_directory("bno085_imu"),
            "config",
            "bno085_imu.yaml",
        )

    x = LaunchConfiguration("x")
    y = LaunchConfiguration("y")
    z = LaunchConfiguration("z")
    roll = LaunchConfiguration("roll")
    pitch = LaunchConfiguration("pitch")
    yaw = LaunchConfiguration("yaw")
    parent = LaunchConfiguration("parent_frame")
    child = LaunchConfiguration("child_frame")

    imu_node = Node(
        package="bno085_imu",
        executable="bno085_imu_node",
        name="bno085_imu_node",
        output="screen",
        parameters=[params_file],
    )

    imu_static_tf = Node(
        package="tf2_ros",
        executable="static_transform_publisher",
        name="imu_static_tf",
        output="screen",
        arguments=[
            "--x",
            x,
            "--y",
            y,
            "--z",
            z,
            "--roll",
            roll,
            "--pitch",
            pitch,
            "--yaw",
            yaw,
            "--frame-id",
            parent,
            "--child-frame-id",
            child,
        ],
    )

    return [imu_node, imu_static_tf]


def generate_launch_description():
    return LaunchDescription(
        [
            # --- TF 取り付け位置 [m] ---
            DeclareLaunchArgument("x", default_value="0.05"),
            DeclareLaunchArgument("y", default_value="0.00"),
            DeclareLaunchArgument("z", default_value="0.03"),
            # --- TF 取り付け角度 [rad] ---
            DeclareLaunchArgument("roll", default_value="0.0"),
            DeclareLaunchArgument("pitch", default_value="0.0"),
            DeclareLaunchArgument("yaw", default_value="0.0"),
            # --- フレーム名 ---
            DeclareLaunchArgument("parent_frame", default_value="base_link"),
            DeclareLaunchArgument("child_frame", default_value="imu_link"),
            # bno085_imu_node に渡す YAML パラメータファイル
            # 空文字('') の場合は bno085_imu/config/bno085_imu.yaml にフォールバック
            DeclareLaunchArgument(
                "params_file",
                default_value="",
                description=(
                    "Path to bno085_imu_node parameter YAML. "
                    "If empty, falls back to bno085_imu/config/bno085_imu.yaml."
                ),
            ),
            OpaqueFunction(function=_make_nodes),
        ]
    )
