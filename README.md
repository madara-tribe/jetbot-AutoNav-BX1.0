# jetbot-AutoNav-BX1 — Autonomous Farm-Road Navigation Robot (v1.0, learning phase)

[日本語](README.jp.md)

A personal robotics project toward a robot that drives autonomously on farm roads. The end goal is a crawler robot; as a first step, I validated the basics of ROS2 autonomous navigation on a low-cost JetBot (Jetson Nano).

**This repository is closed at v1.0.** Phases 0–5 (Docker environment, sensors, TF, SLAM, EKF) are complete. Work stopped at Phase 6 (Nav2), and the repository was wrapped up as a record of the learning phase. Development will continue in BX2.

## Status

| Phase | Content | Status |
|---|---|---|
| 0 | Approach: reach Nav2 with 2D LiDAR + slam_toolbox | ✅ |
| 1 | ROS2 Humble in Docker on Jetson Nano | ✅ [log](doc/phases/phase1.md) |
| 2 | Base, IMU, camera and TF from a single bringup; drive with `/cmd_vel` | ✅ [log](doc/phases/phase2.md) |
| 3 | Camera calibration, rosbag record and playback | ✅ [log](doc/phases/phase3.md) |
| 4 | LiDAR, map building and saving with slam_toolbox | ✅ [log](doc/phases/phase4.md) |
| 5 | EKF (robot_localization) fusing open-loop odom and IMU; parameters fixed from measurements; odom heading corrected with IMU yaw | ✅ [log](doc/phases/phase5.md) |
| 6 | Short-range autonomous navigation with Nav2 | ⏸ Stopped [details](doc/phases/phase6_stall.md) |

Full roadmap: [doc/roadmap.pdf](doc/roadmap.pdf)

## Hardware

- NVIDIA Jetson Nano 4GB (JetPack 4.5)
- JetBot (differential drive, no wheel encoders)
- 2D LiDAR: Slamtec RPLIDAR A1M8-R6
- IMU: Adafruit BNO085 (I2C)
- Camera: Logicool BRIO 100 (USB)

Details and mounting positions: [doc/hardware/components.md](doc/hardware/components.md)

## Software

```
/cmd_vel ──> jetbot_base_node ──> motors (PWM)
    │
    └──> openloop_odom_node ──> /odom ─┐
                      ↑                ├──> ekf_node ──> /odometry/filtered, TF odom→base_link
bno085_imu_node ──> /imu/data ─────────┘
rplidar_node ──> /scan ──> slam_toolbox ──> /map, TF map→odom
v4l2_camera ──> /image_raw, /camera_info
```

TF: `map → odom → base_link → {imu_link, laser, camera_link}`

| Package | Content |
|---|---|
| `jetbot_autonav/jetbot_bringup` | Single bringup entry (`bx_bringup.launch.py`), central config (`config/bx_bringup.yaml`), EKF and SLAM configs, open-loop odom node |
| `jetbot_autonav/jetbot_base` | `/cmd_vel` → left/right motors |
| `jetbot_autonav/bno085_imu` | ROS2 driver for the BNO085 (written for this project) |
| `jetbot_autonav/rplidar_ros` | Slamtec RPLIDAR driver (vendored) |
| `docker/` | Dockerfiles, run script, udev rules, camera calibration |
| `scripts/` | Preflight (`check.sh`), sensor tests, helper scripts |

## Quick start

```bash
# Host: set up udev, then build the images
cd docker && make run1 && make run2
make in                                      # enter the container

# Inside the container
ros2 launch jetbot_bringup bx_bringup.launch.py
bash scripts/check.sh                        # check from another terminal
```

Full procedure (udev, cleanup, rosbag, saving a map): [doc/runbook/bringup_and_cleanup.md](doc/runbook/bringup_and_cleanup.md)

## Documents

Most documents are in Japanese.

| File | Content |
|---|---|
| [doc/SKILLS.md](doc/SKILLS.md) | Skills gained in BX1 |
| [doc/KNOWN_ISSUES.md](doc/KNOWN_ISSUES.md) | Open issues |
| [doc/phases/](doc/phases/) | Work log, problems and fixes for each phase |
| [doc/runbook/](doc/runbook/) | Startup, cleanup and check procedures; parameter checklist |
| [doc/hardware/](doc/hardware/) | Parts, mounting positions, dimensions |
| [doc/notes/](doc/notes/) | Concept Q&A, notes on odometry options |

## Development

Python formatting and linting use `ruff`, managed with `uv` (separate from the ROS2 build; used only in GitHub Actions).

```bash
uv sync --frozen
uv run ruff format --check .
uv run ruff check .
```

## License

Apache License 2.0 ([LICENSE](LICENSE)). `jetbot_autonav/rplidar_ros/` is Slamtec code under the BSD license (its own `LICENSE` takes precedence).
