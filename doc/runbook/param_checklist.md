# JetBot パラメータ確認チェックリスト
# 作成日: 2026-03-17
# 対象: JetBot (Jetson Nano / ROS2 Humble / Docker)
#
# 使い方:
#   ros2 launch jetbot_bringup bx_bringup.launch.py 起動後、
#   各コマンドを実行して期待値と一致することを確認する。
#   確認済みの項目は [ ] を [x] に変更する。
#
# =============================================================

## 起動コマンド
```
ros2 launch jetbot_bringup bx_bringup.launch.py
```

---

## ① JetBotボディ (jetbot_base_node)

### パラメータ確認
```bash
ros2 param get /jetbot_base_node min_pwm
# 期待値: 0.25
# 根拠: linear.x=0.63 が動作最小値 → 0.63 × max_pwm(0.40) = 0.252 → 0.25

ros2 param get /jetbot_base_node max_pwm
# 期待値: 0.40

ros2 param get /jetbot_base_node turn_gain
# 期待値: 0.60

ros2 param get /jetbot_base_node timeout_sec
# 期待値: 0.5
```

### 動作確認
```bash
# 最小速度でモーターが動くか確認
ros2 topic pub --once /cmd_vel geometry_msgs/msg/Twist \
  "{linear: {x: 0.63}, angular: {z: 0.0}}"
# → モーターが動けば合格

# 停止確認 (watchdog)
# cmd_vel を止めて 0.5s 後にモーターが停止するか目視確認
```

### チェックリスト
- [ ] min_pwm = 0.25
- [ ] max_pwm = 0.40
- [ ] 最小速度(linear.x=0.63)でモーターが動く
- [ ] cmd_vel停止後 0.5s でモーター停止

---

## ② openloop_odom (openloop_odom_node)

### パラメータ確認
```bash
ros2 param get /openloop_odom_node linear_scale
# 期待値: 0.12
# 根拠: 1.0m実走 → odom 1.428m → 0.17 × (1.0/1.428) = 0.119 → 0.12

ros2 param get /openloop_odom_node angular_scale
# 期待値: 0.52
# 根拠: 90度回転 → odom 3.04rad(174°) → (π/2) / 3.04 = 0.517 → 0.52

ros2 param get /openloop_odom_node publish_tf
# 期待値: false (TFはEKFに任せる)

ros2 param get /openloop_odom_node cmd_timeout_sec
# 期待値: 0.5
```

### 動作確認
```bash
# 1.0m直進後のodom値確認
ros2 topic echo /odom --once | grep "x:"
# 期待値: pose.position.x ≈ 1.0 前後

# covariance確認 (P[14], P[21], P[28] が 1e6 になっているか)
ros2 topic echo /odom --once | grep -A40 "covariance" | head -42
# 期待値: 15番目・22番目・29番目の要素が 1000000.0

# 受信レート
ros2 topic hz /odom
# 期待値: ~30 Hz
```

### チェックリスト
- [ ] linear_scale = 0.12
- [ ] angular_scale = 0.52
- [ ] publish_tf = false
- [ ] /odom が 30Hz で配信されている
- [ ] pose covariance P[14]=P[21]=P[28] = 1e6
- [ ] twist covariance T[14]=T[21]=T[28] = 1e6

---

## ③ IMU (bno085_imu_node)

### パラメータ確認
```bash
ros2 param get /bno085_imu_node i2c_address
# 期待値: 74 (= 0x4A)

ros2 param get /bno085_imu_node rate_hz
# 期待値: 100.0

ros2 param get /bno085_imu_node frame_id
# 期待値: imu_link

ros2 param get /bno085_imu_node publish_orientation
# 期待値: true
```

### covariance確認
```bash
# orientation_covariance[0] が 1e-05 になっているか
# (旧値 0.01 のままなら bno085_imu.yaml が未反映)
ros2 topic echo /imu/data --once | grep -A3 "orientation_covariance"
# 期待値: 先頭要素 = 1e-05

# angular_velocity_covariance[0]
ros2 topic echo /imu/data --once | grep -A3 "angular_velocity_covariance"
# 期待値: 先頭要素 = 0.0004 (= 4e-4)

# linear_acceleration_covariance[0]
ros2 topic echo /imu/data --once | grep -A3 "linear_acceleration_covariance"
# 期待値: 先頭要素 = 0.02 (= 2e-2)
```

### TF確認
```bash
ros2 run tf2_ros tf2_echo base_link imu_link
# 期待値:
#   Translation: [0.10, 0.000, 0.11]
#   Rotation: [0.0, 0.0, 0.0, 1.0]
# 根拠: base_link原点から前方10cm・床面から11cmに実測
```

### 受信レート確認
```bash
ros2 topic hz /imu/data
# 期待値: ~100 Hz
```

### チェックリスト
- [ ] i2c_address = 0x4A (74)
- [ ] rate_hz = 100.0
- [ ] /imu/data が 100Hz で配信されている
- [ ] orientation_covariance[0] = 1e-05
- [ ] angular_velocity_covariance[0] = 4e-4
- [ ] linear_acceleration_covariance[0] = 2e-2
- [ ] TF Translation = [0.10, 0.00, 0.11]

---

## ④ LiDAR (rplidar / rplidar_ros)

### TF確認
```bash
ros2 run tf2_ros tf2_echo base_link laser
# 期待値:
#   Translation: [0.020, 0.000, 0.165]
#   Rotation: [0.0, 0.0, 0.0, 1.0]
```

### スキャン品質確認
```bash
# 受信レート
ros2 topic hz /scan
# 期待値: 7~10 Hz

# range_min / range_max
ros2 topic echo /scan --once | grep -E "range_min|range_max"
# 期待値: range_min=0.15, range_max=12.0

# 無効点(inf)の割合
ros2 topic echo /scan --once --field ranges | python3 -c "
import sys, math
vals = list(map(float, sys.stdin.read().strip().split('\n')))
total = len(vals)
inf_c = sum(1 for v in vals if math.isinf(v))
print(f'総点数: {total}, inf: {inf_c} ({100*inf_c/total:.1f}%)')
"
# 期待値: inf率 < 15%
```

### チェックリスト
- [ ] /scan が 7~10Hz で配信されている
- [ ] TF Translation = [0.020, 0.000, 0.165]
- [ ] range_min = 0.15
- [ ] inf率 < 15%

---

## ⑤ カメラ (v4l2_camera_node)

### パラメータ確認
```bash
ros2 param get /v4l2_camera_node video_device
# 期待値: /dev/video-cam  (udev固定名 → /dev/video0 のsymlink)

ros2 param get /v4l2_camera_node image_width
# 期待値: 640

ros2 param get /v4l2_camera_node image_height
# 期待値: 480
```

### TF確認
```bash
ros2 run tf2_ros tf2_echo base_link camera_link
# 期待値:
#   Translation: [0.14, 0.000, 0.16]  ← 暫定値・要実測
#   Rotation: [0.0, 0.0, 0.0, 1.0]
```

### 受信確認
```bash
ros2 topic hz /image_raw
# 期待値: ~30 Hz

# デバイスのsymlink確認
ls -la /dev/video-cam
# 期待値: /dev/video-cam -> /dev/video0
```

### チェックリスト
- [ ] video_device = /dev/video-cam
- [ ] /image_raw が ~30Hz で配信されている
- [ ] TF Translation = [0.14, 0.000, 0.16] (暫定値)

---

## ⑥ EKF (ekf_filter_node)

### パラメータ確認
```bash
ros2 param get /ekf_filter_node sensor_timeout
# 期待値: 0.5 (Jetson Nano負荷対策・slam transform_timeoutと統一)

ros2 param get /ekf_filter_node publish_tf
# 期待値: true  (odom→base_link TFをEKFが発行)

ros2 param get /ekf_filter_node two_d_mode
# 期待値: true

ros2 param get /ekf_filter_node frequency
# 期待値: 30.0
```

### 動作確認
```bash
# EKF出力トピック確認
ros2 topic hz /odometry/filtered
# 期待値: ~30 Hz

# EKFが odom + imu の両方を受信しているか
ros2 topic echo /odometry/filtered --once | grep "frame_id"
# 期待値: frame_id: odom
```

### チェックリスト
- [ ] sensor_timeout = 0.5
- [ ] publish_tf = true
- [ ] two_d_mode = true
- [ ] /odometry/filtered が 30Hz で配信されている

---

## ⑦ SLAM Toolbox (slam_toolbox)

### パラメータ確認
```bash
ros2 param get /slam_toolbox minimum_travel_distance
# 期待値: 0.1 (0.05→0.10: 振動による誤更新抑制)

ros2 param get /slam_toolbox minimum_travel_heading
# 期待値: 0.1 (0.05→0.10: 向きブレによる誤更新抑制)

ros2 param get /slam_toolbox scan_buffer_maximum_scan_distance
# 期待値: 5.5 (max_laser_range=6.0 と整合)

ros2 param get /slam_toolbox transform_timeout
# 期待値: 0.5

ros2 param get /slam_toolbox max_laser_range
# 期待値: 6.0
```

### 動作確認
```bash
# マップ生成確認
ros2 topic hz /map
# 期待値: ~0.5 Hz (map_update_interval=2.0s)

# マップ保存テスト
ros2 run nav2_map_server map_saver_cli -f ~/mymap
# → mymap.pgm / mymap.yaml が生成されれば合格
```

### チェックリスト
- [ ] minimum_travel_distance = 0.1
- [ ] minimum_travel_heading = 0.1
- [ ] scan_buffer_maximum_scan_distance = 5.5
- [ ] transform_timeout = 0.5
- [ ] max_laser_range = 6.0
- [ ] /map が配信されている

---

## ⑧ TFツリー全体 (最終確認)

```bash
ros2 run tf2_tools view_frames
# → frames.pdf が生成される

# 期待されるTFツリー:
# map
#  └── odom              ← EKF (ekf_filter_node) が発行
#       └── base_link
#            ├── imu_link    ← static TF (x=0.10, z=0.11)
#            ├── laser       ← static TF (x=0.02, z=0.165)
#            └── camera_link ← static TF (x=0.14, z=0.16)

# テキストで各TFを個別確認
ros2 run tf2_ros tf2_echo map base_link
ros2 run tf2_ros tf2_echo odom base_link
ros2 run tf2_ros tf2_echo base_link imu_link
ros2 run tf2_ros tf2_echo base_link laser
ros2 run tf2_ros tf2_echo base_link camera_link
```

### チェックリスト
- [ ] map → odom → base_link の連鎖が存在する
- [ ] base_link → imu_link が存在する
- [ ] base_link → laser が存在する
- [ ] base_link → camera_link が存在する

---

## パラメータ設定値 早見表

| カテゴリ         | パラメータ                         | 設定値       | 根拠・備考                          |
|------------------|------------------------------------|--------------|-------------------------------------|
| JetBotボディ     | min_pwm                            | 0.25         | linear.x=0.63 × max_pwm(0.40)      |
| JetBotボディ     | max_pwm                            | 0.40         | 安全速度上限                        |
| openloop_odom    | linear_scale                       | 0.12         | 1.0m実走 → odom 1.428m から算出    |
| openloop_odom    | angular_scale                      | 0.52         | 90度回転 → odom 174度 から算出     |
| openloop_odom    | publish_tf                         | false        | TFはEKFに統一                       |
| IMU TF           | x                                  | 0.10 m       | base_link原点から前方10cm 実測      |
| IMU TF           | z                                  | 0.11 m       | 床面から11cm 実測                   |
| IMU covariance   | orientation_covariance[diag]       | 1e-05        | 実測653サンプル × 安全係数5         |
| IMU covariance   | angular_velocity_covariance[diag]  | 4e-04        | 実測653サンプル × 安全係数5         |
| IMU covariance   | linear_acceleration_covariance[diag]| 2e-02       | 実測653サンプル × 安全係数5         |
| LiDAR TF         | x                                  | 0.02 m       | tf2_echo確認済み                    |
| LiDAR TF         | z                                  | 0.165 m      | tf2_echo確認済み                    |
| Camera           | video_device                       | /dev/video-cam | udev固定名 (→ /dev/video0)        |
| EKF              | sensor_timeout                     | 0.5 s        | Jetson Nano負荷対策                 |
| SLAM             | minimum_travel_distance            | 0.10 m       | 振動による誤更新抑制                |
| SLAM             | minimum_travel_heading             | 0.10 rad     | 向きブレによる誤更新抑制            |
| SLAM             | scan_buffer_maximum_scan_distance  | 5.5 m        | max_laser_range(6.0)と整合         |
| SLAM             | transform_timeout                  | 0.5 s        | EKFと統一                           |
| SLAM             | max_laser_range                    | 6.0 m        | RPLIDAR A1M8 実用最大距離           |

---
# End of checklist
