# jetbot-AutoNav-BX1 — 農道の自律走行ロボ（v1.0、学習フェーズ）

[English](README.md)

農道を自律走行するロボットを作るための個人プロジェクトです。最終的にはクローラ型のロボットで走らせることを目標にし、その前段として、安価な JetBot（Jetson Nano）で ROS2 の自律走行の基礎を検証しました。

**このリポジトリは v1.0 で区切っています。** Phase 0〜5（Docker の環境、センサ、TF、SLAM、EKF）が完了し、Phase 6（Nav2）で止まった時点で、学習フェーズの記録としてまとめました。BX2 で開発を続ける予定です。

## 到達点

| Phase | 内容 | 状態 |
|---|---|---|
| 0 | 方針：2D LiDAR + slam_toolbox で Nav2 まで進む | ✅ |
| 1 | Jetson Nano 上の Docker で ROS2 Humble を動かす | ✅ [記録](doc/phases/phase1.md) |
| 2 | ベース・IMU・カメラ・TF を 1 回の bringup で起動し、`/cmd_vel` で動かす | ✅ [記録](doc/phases/phase2.md) |
| 3 | カメラの校正、rosbag の録画と再生 | ✅ [記録](doc/phases/phase3.md) |
| 4 | LiDAR の追加、slam_toolbox で地図を作って保存 | ✅ [記録](doc/phases/phase4.md) |
| 5 | robot_localization の EKF で open-loop odom と IMU を融合、パラメータを実測で固定、IMU の yaw で odom を補正 | ✅ [記録](doc/phases/phase5.md) |
| 6 | Nav2 で短い距離を自律走行 | ⏸ 停止 [経緯](doc/phases/phase6_stall.md) |

ロードマップの全体：[doc/roadmap.pdf](doc/roadmap.pdf)

## ハードウェア

- NVIDIA Jetson Nano 4GB（JetPack 4.5）
- JetBot（差動二輪、ホイールエンコーダなし）
- 2D LiDAR：Slamtec RPLIDAR A1M8-R6
- IMU：Adafruit BNO085（I2C）
- カメラ：Logicool BRIO 100（USB）

詳細と取り付け位置：[doc/hardware/components.md](doc/hardware/components.md)

## ソフトウェア

```
/cmd_vel ──> jetbot_base_node ──> モータ（PWM）
    │
    └──> openloop_odom_node ──> /odom ─┐
                      ↑                ├──> ekf_node ──> /odometry/filtered, TF odom→base_link
bno085_imu_node ──> /imu/data ─────────┘
rplidar_node ──> /scan ──> slam_toolbox ──> /map, TF map→odom
v4l2_camera ──> /image_raw, /camera_info
```

TF：`map → odom → base_link → {imu_link, laser, camera_link}`

| パッケージ | 中身 |
|---|---|
| `jetbot_autonav/jetbot_bringup` | bringup の入口（`bx_bringup.launch.py`）、全体の設定（`config/bx_bringup.yaml`）、EKF と SLAM の設定、open-loop odom のノード |
| `jetbot_autonav/jetbot_base` | `/cmd_vel` → 左右モータ |
| `jetbot_autonav/bno085_imu` | BNO085 の ROS2 ドライバ（自作） |
| `jetbot_autonav/rplidar_ros` | Slamtec の RPLIDAR ドライバ（同梱） |
| `docker/` | Dockerfile、起動スクリプト、udev のルール、カメラの校正ファイル |
| `scripts/` | preflight（`check.sh`）、センサの単体テスト、補助スクリプト |

## 動かし方

```bash
# ホスト：udev を設定してイメージを作る
cd docker && make run1 && make run2
make in                                      # コンテナに入る

# コンテナの中
ros2 launch jetbot_bringup bx_bringup.launch.py
bash scripts/check.sh                        # 別のターミナルで確認
```

手順の全体（udev、掃除、rosbag、地図の保存）：[doc/runbook/bringup_and_cleanup.md](doc/runbook/bringup_and_cleanup.md)

## ドキュメント

| ファイル | 中身 |
|---|---|
| [doc/SKILLS.md](doc/SKILLS.md) | BX1 で身につけた技術の一覧 |
| [doc/KNOWN_ISSUES.md](doc/KNOWN_ISSUES.md) | 未解決の問題 |
| [doc/phases/](doc/phases/) | フェーズごとの作業記録と、起きた問題と対処 |
| [doc/runbook/](doc/runbook/) | 起動・掃除・確認の手順、パラメータの確認の一覧 |
| [doc/hardware/](doc/hardware/) | 部品、取り付け位置、寸法 |
| [doc/notes/](doc/notes/) | 概念の Q&A、odom の方式の調査メモ |

## 開発メモ

Python のフォーマットと lint は `ruff` で、`uv` で管理しています（ROS2 のビルドとは別で、GitHub Actions だけで使います）。

```bash
uv sync --frozen
uv run ruff format --check .
uv run ruff check .
```

## ライセンス

Apache License 2.0（[LICENSE](LICENSE)）。`jetbot_autonav/rplidar_ros/` は Slamtec のコードで、BSD ライセンスです（そのフォルダの `LICENSE` が優先されます）。
