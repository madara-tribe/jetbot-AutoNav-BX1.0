"""
jetbot_base.launch.py

jetbot_base_node を単体で起動するlaunchファイル。
bx_bringup.launch.py から IncludeLaunchDescription で呼ばれることを想定しているが、
単独での起動・デバッグ時にも使用できる。

Usage (standalone):
  ros2 launch jetbot_base jetbot_base.launch.py
  ros2 launch jetbot_base jetbot_base.launch.py params_file:=/path/to/custom.yaml
"""

# [変更点1] 標準ライブラリを先頭に移動（PEP8準拠）
import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    # jetbot_base パッケージの share ディレクトリ
    share = get_package_share_directory("jetbot_base")
    params_file_default = os.path.join(share, "config", "jetbot_base.yaml")

    # [変更点2] DeclareLaunchArgument を先に定義し、その後で LaunchConfiguration を参照
    #   修正前: LaunchConfiguration を DeclareLaunchArgument より前に定義していた
    #   修正後: 宣言 → 参照の順序が明確になり可読性が向上する
    declare_params_file = DeclareLaunchArgument(
        "params_file",
        default_value=params_file_default,
        description="Full path to the YAML parameter file for jetbot_base_node.",
    )

    params_file = LaunchConfiguration("params_file")

    jetbot_base_node = Node(
        package="jetbot_base",
        executable="jetbot_base_node",
        name="jetbot_base_node",
        output="screen",
        parameters=[params_file],
    )

    return LaunchDescription(
        [
            declare_params_file,
            jetbot_base_node,
        ]
    )
