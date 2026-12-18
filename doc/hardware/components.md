# ハードウェア構成

| 部品 | 型番 | 接続 | ROS2 での名前 |
|---|---|---|---|
| コンピュータ | NVIDIA Jetson Nano 4GB（JetPack 4.5 / L4T 32.5） | — | — |
| 車体 | JetBot（差動二輪、Adafruit MotorHAT でモータ駆動） | I2C | `jetbot_base_node`（`/cmd_vel` を受ける） |
| 2D LiDAR | Slamtec RPLIDAR A1M8-R6 | USB（udev で `/dev/ttyLIDAR`） | `rplidar_node` → `/scan`（frame: `laser`） |
| IMU | Adafruit BNO085（[製品ページ](https://www.adafruit.com/product/4754)） | I2C（`/dev/i2c-1`） | `bno085_imu_node` → `/imu/data`（frame: `imu_link`） |
| カメラ | Logicool BRIO 100（C660GR） | USB（udev で `/dev/video-cam`） | `v4l2_camera` → `/image_raw`、`/camera_info`（frame: `camera_link`） |
| 記憶装置 | microSD | — | — |

ホイールエンコーダはありません。odom は cmd_vel の積分（open-loop）と IMU の yaw で作っています。

## 取り付け位置（TF）

**実機で使っている値は `jetbot_autonav/jetbot_bringup/config/bx_bringup.yaml` です。** Phase 5.5 で測り直した値が入っています（単位 m、`base_link` = 左右のホイールの接地中心）。

| フレーム | x | y | z |
|---|---|---|---|
| `imu_link` | 0.10 | 0.0 | 0.11 |
| `camera_link` | 0.14 | 0.0 | 0.16 |
| `laser` | 0.02 | 0.0 | 0.165 |

取り付けの yaw はすべて 0.0 で、校正していません（[KNOWN_ISSUES.md](../KNOWN_ISSUES.md)）。

このフォルダのほかのファイルは、それより前の測定の記録です。値が上の表と一部違います。

- [jetbot_sensor_diagram.txt](jetbot_sensor_diagram.txt)：センサ配置の図（cm、初期の測定）
- [robot_dimensions.yaml](robot_dimensions.yaml)：車体・ホイール・キャスターの実測寸法（URDF を作るために測ったもの）

## 配線・デバイスの固定名

- udev のルール：`docker/udev/99-video-cam.rules`、`docker/udev/99-jetbot-lidar.rules`
- コンテナへは `docker/run.sh` が `--device` で 1 つずつ渡す（`/dev` を丸ごと渡さない）
- IMU の配線と I2C の確認：`scripts/tests/imu_test/imu_wiring_diagram.txt`、`i2c_scan.py`
