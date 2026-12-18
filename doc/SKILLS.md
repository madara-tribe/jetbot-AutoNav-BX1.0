# BX1 で身につけた技術

BX1（JetBot、Phase 0〜5）で実際に手を動かして身につけた技術の一覧です。「場所」は証拠になるファイル、「持ち出し」は機体やセンサの構成が変わっても使えるかの目安です。

- ◎ そのまま使える
- ○ 考え方や手順は使える（中身は差し替え）
- △ この構成に固有

## 環境・運用

| 技術 | やったこと | 場所 | 持ち出し |
|---|---|---|---|
| Jetson 上の Docker で ROS2 | JetPack 4.5（Ubuntu 18.04）の Jetson Nano で、Docker の中に ROS2 Humble を立てた。base と dev の 2 段のイメージ、タグを固定 | `docker/Dockerfile.*`、`docker/Makefile` | ◎ |
| 起動スクリプト | 起動中なら `docker exec` で入る、デバイスとマウントを固定する `run.sh` | `docker/run.sh` | ◎ |
| デバイスの固定名 | udev で `/dev/video-cam`、`/dev/ttyLIDAR` に固定し、`docker --device` で 1 つずつ渡す（`/dev` を丸ごと渡さない） | `docker/udev/` | ◎ |
| DDS の安定化 | FastDDS の共有メモリのエラーを、`FASTDDS_BUILTIN_TRANSPORTS=UDPv4` で回避 | `docker/run.sh`、[phase2](phases/phase2.md) | ◎ |
| Python の依存の衝突 | pip の NumPy 2.x と apt の OpenCV の衝突を、apt の numpy に固定して解消 | [phase1](phases/phase1.md) | ◎ |
| 上流のライブラリの切り出し | JetBot ライブラリの import が `qwiic.scan()` で固まる問題を、モータ制御だけを抜き出して差し替えて解消 | `docker/jetbot_motor.py`、[phase1](phases/phase1.md) | ○ |
| bringup の入口を 1 つにする | すべてのノードを `bx_bringup.launch.py` 1 つから起動し、設定は `bx_bringup.yaml` に集める | `jetbot_bringup/launch/`、`config/bx_bringup.yaml` | ◎ |
| 起動順の競合 | EKF が TF を出す前に slam_toolbox が動いて失敗する問題を、`TimerAction` で 5 秒遅らせて回避 | `bx_bringup.launch.py` | ◎ |
| 掃除の手順 | ノードの増殖・残骸・defunct からの復旧（pkill、daemon の再起動、Ctrl+Z を使わない） | [runbook](runbook/bringup_and_cleanup.md) | ◎ |
| preflight | トピック・TF・ノードの重複を起動後に自動で確かめる | `scripts/check.sh` | ◎ |
| YAML の注意 | 全角文字で libyaml が落ちることがある → コメントは ASCII にする | — | ◎ |
| コードの品質管理 | ruff（uv で管理）と GitHub Actions | `pyproject.toml`、`.github/workflows/` | ◎ |

## センサとドライバ

| 技術 | やったこと | 場所 | 持ち出し |
|---|---|---|---|
| ベースのノード | `/cmd_vel` → 左右モータの PWM。指令が途切れたら止まる。`min_pwm` を実測で決めた | `jetbot_base/` | ○ |
| IMU のドライバを自作 | BNO085 を I2C で読む ROS2 ノード。I2C ロックのタイムアウト、読み取り失敗の扱い | `bno085_imu/` | ○ |
| 共分散を実測で決める | 静止 653 サンプルの分散 × 安全係数 5 で IMU の共分散を決めた | `bno085_imu/config/`、[phase5](phases/phase5.md) | ◎ |
| カメラの校正 | K/D を求めて camera_info として配信 | `docker/camera_info/` | ◎ |
| LiDAR のドライバ | RPLIDAR のドライバを同梱して udev で固定。上流のバグ（`scan_mode`）も見つけた | `rplidar_ros/`、[KNOWN_ISSUES](KNOWN_ISSUES.md) | ○ |
| センサの単体テスト | IMU の I2C スキャン、カメラ・モータの単体の確認 | `scripts/tests/` | ○ |

## TF・自己位置・地図

| 技術 | やったこと | 場所 | 持ち出し |
|---|---|---|---|
| TF の設計 | `map → odom → base_link → {imu_link, laser, camera_link}`。取り付け位置を実測して static TF に | `config/bx_bringup.yaml`、[hardware](hardware/components.md) | ◎ |
| TF の発行者を 1 つにする | `odom → base_link` を出すのは EKF だけ（openloop_odom は `publish_tf: false`） | `config/ekf.yaml` | ◎ |
| open-loop odom | エンコーダなしで cmd_vel を積分して odom を作る。中点法、共分散の設定 | `openloop_odom_node.py` | △ |
| スケールの校正 | 1.0m 直進と 90° 旋回で `linear_scale` / `angular_scale` を実測で決めた | `config/bx_bringup.yaml` | ○ |
| odom の向きを IMU で補正 | Plan B VIO：IMU の yaw が新しければそれを使い、古ければ cmd_vel の積分に戻る | `openloop_odom_node.py` | ○ |
| EKF | robot_localization で odom と IMU を融合（`two_d_mode`、30Hz）。設定の考え方 | `config/ekf.yaml` | ◎ |
| SLAM | slam_toolbox で地図を作って保存。`throttle_scans` で Jetson Nano の負荷を下げる | `config/slam_params.yaml`、`mapper_params.yaml` | ○ |
| 良い地図の取り方 | 箱より壁（動かない構造物）の方が地図の質が良い。ループを閉じる。四角や 8 の字のコースで複数回走る | [phase5](phases/phase5.md) の補足 | ◎ |
| rosbag | 録画・再生の正しい手順（bringup を止めてから再生する） | [runbook](runbook/bringup_and_cleanup.md) | ◎ |
| URDF/xacro | `caster_z` は半径と同じにする、`base_link` は空のリンクにして `chassis_link` を子にする、xacro は `subprocess` で展開する | [hardware/robot_dimensions.yaml](hardware/robot_dimensions.yaml) | ○ |

## 進め方

| 技術 | やったこと | 場所 | 持ち出し |
|---|---|---|---|
| フェーズと完了条件 | フェーズごとに完了条件を決め、満たすまで次に進まない | [roadmap.pdf](roadmap.pdf) | ◎ |
| 問題の記録 | 症状・原因・対処を毎回書き残す | [phases/](phases/) | ◎ |
| 手詰まりのときの判断 | 案を 4 つ並べ、変更の大きさ・費用・学習の価値で比べた | [phase6_stall](phases/phase6_stall.md) | ◎ |

## 学んだが身につけきれていないもの

- Nav2（ライフサイクル、AMCL、costmap、Behavior Tree）：起動の段階で止まった
- 走行中のノイズを入れた共分散の調整、EKF の process noise の調整
