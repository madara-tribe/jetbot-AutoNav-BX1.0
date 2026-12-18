# 未解決の問題（v1.0 の時点）

v1.0 ではコードを直さず、ここに記録だけ残します。

## 止まった原因（Phase 6）

| 問題 | 内容 | 状態 |
|---|---|---|
| Nav2 のライフサイクル | Nav2 のノードが `unconfigured` のまま進まない。Lifecycle Manager の autostart が効かない | 未解決。経緯は [phases/phase6_stall.md](phases/phase6_stall.md) |
| 地図のパス | `map.yaml` の `image` に書いたパスが誤っていた | 原因は分かったが、Phase 6 の構成ごと止めた |

## 自己位置（odom・EKF・IMU）

| 問題 | 内容 | 優先度 |
|---|---|---|
| EKF と VIO の前提の食い違い | BNO085 は磁力計込みの絶対方位を出している（`use_game_quaternion=false`）。EKF は `imu0_relative: true` で相対値として扱い、`openloop_odom_node` は同じ yaw を絶対値として使う。同じトピックを 2 か所が違う前提で読んでいる可能性がある | 高 |
| 取り付けの yaw が未校正 | `bx_bringup.yaml` の `imu.yaw` と `lidar.tf_yaw` は 0.0 のまま。実測の根拠がない | 中 |
| IMU の校正状態を見ていない | `bno085_imu_node` は BNO085 の `calibration_status` を確認も公開もしていない（`scripts/tests/imu_test/test_bno085.py` にはロジックがある） | 中 |
| IMU の共分散 | 静止 60 秒（653 サンプル）の実測だけで決めている。走行中の振動は入っていない | 低 |
| I2C の読み取り失敗 | 警告を出すだけで、自動で復旧しない | 低 |
| open-loop odom の限界 | エンコーダがないので、滑りや床の違いで距離がずれる。スケールは床の条件ごとに変わる | 構成上の限界 |

## LiDAR・SLAM

| 問題 | 内容 | 優先度 |
|---|---|---|
| `scan_mode` が渡っていない | `jetbot_autonav/rplidar_ros/launch/rplidar_a1_launch.py` は `scan_mode` を launch 引数として宣言しているが、Node の `parameters` に入れていない。どの値を渡してもファームウェアの既定のモードで動く（同梱した上流のコード） | 高 |
| 自己遮蔽を確認していない | LiDAR（z=0.165m）の視野をカメラの支柱などがふさいでいないか未確認 | 中 |
| 地図の更新が遅い | `throttle_scans: 3` で、5.5Hz のスキャンを実効 1.8Hz でしか使っていない。速く走ると地図がずれやすい | 低 |
| scan matching の探索幅 | VIO で向きの精度が上がった前提での見直しはしていない | 低 |

## 環境・その他

| 問題 | 内容 |
|---|---|
| `run.sh` の既定のパス | カメラ校正ファイルの既定のパスが旧名の `selfdrive_base/Docker/camera_info/` のまま。今のリポジトリでは `docker/camera_info/uvc_camera.yaml` |
| YAML の日本語コメント | 「YAML のコメントは ASCII だけ」というルールを決めたが、`bx_bringup.yaml` には日本語のコメントが残っている（今の環境では読めている） |
| TF の値の記録が 3 種類ある | `bx_bringup.yaml`（実機で使う値）、`doc/hardware/jetbot_sensor_diagram.txt`、`robot_dimensions.yaml` で値が違う。正しいのは `bx_bringup.yaml`（[hardware/components.md](hardware/components.md)） |
| Jupyter にトークンがない | `run.sh` が起動する Jupyter は `--ServerApp.token=''` で、同じネットワークの誰でも開ける。家の LAN の中だけで使う前提 |
| CI | 以前はフォルダ名が `.github/workflow`（単数形）で、GitHub Actions が一度も動いていなかった。v1.0 で `workflows` に直した |
