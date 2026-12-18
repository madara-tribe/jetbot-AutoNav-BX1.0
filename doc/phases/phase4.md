# Phase 4：SLAM の導入（LiDAR）

**目的**：2D LiDAR で地図を作り、保存する。

**やったこと**
- RPLIDAR A1M8 を水平に固定し、udev で `/dev/ttyLIDAR` に固定
- `base_link → laser` の TF を実測値で `bx_bringup.yaml` に記載
- エンコーダがないため、cmd_vel を積分する open-loop odom を作った（`openloop_odom_node.py`）
- slam_toolbox で地図を作り、`map_saver_cli` で保存

**完了条件**
- `/scan` が出る
- TF：`odom → base_link`、`base_link → laser`
- slam_toolbox が `/map` を出し、`map01.pgm` と `map01.yaml` を保存できる

> 下の「作業記録」「問題と対処」は当時の記録をそのまま載せています（bash の包みやコメントの記号を外しただけで、文面は変えていません）。


## 作業記録

元ファイル：`phase4/handled_tasks.txt`

```text
# ============================================================
# handled_tasks.txt
# (JP) このチャットで「実際にやったこと（作業内容）」まとめ（コピペ用）
# ============================================================

############################################
# 0) 目的（Phase4）
- JetBot + 2D LiDAR + ROS2 Humble(Docker) で SLAM（slam_toolbox）を動かし
  /map を生成して map01.pgm + map01.yaml を保存する

############################################
# 1) LiDARをJetBotに搭載してデバイス認識確認
- ホストで /dev/ttyUSB0 / /dev/serial/by-id を確認
- 連続回転（ヘッドの回転）は正常、筐体が回るなら固定を改善

############################################
# 2) DockerでUSBカメラ + LiDAR を同時に使うための run.sh 整備
- --device で /dev/videoX と /dev/ttyUSBX を渡す
- --group-add video / dialout を追加
- コンテナ内に固定名を作る
  - /dev/video-cam -> /dev/video0
  - /dev/ttyLIDAR -> /dev/ttyUSB0（互換のため）

############################################
# 3) LiDARドライバ導入（rplidar_ros）
- git clone（Slamtec/rplidar_ros ros2ブランチ）
- colcon build --symlink-install
- rplidar_node 起動して /scan publish を確認
  - ros2 topic hz /scan
  - ros2 topic echo /scan --once

############################################
# 4) bringup に LiDAR を組み込み（1コマンド化）
- bx_bringup.launch.py に rplidar_a1_launch.py を include
- base_link -> laser の static TF を起動に含める
- enable_lidar / lidar_serial_port / lidar_tf_* で制御できる形に

############################################
# 5) SLAMが進まない原因を特定し、open-loop odom を追加
- jetbot_base_node が /odom と /tf(odom->base_link) を出さないことを確認
- cmd_vel積分の openloop_odom_node.py を作成して /odom + TF を publish
- jetbot_bringup/setup.py の console_scripts に openloop_odom を追加
- bringup から openloop_odom を起動するように統合

############################################
# 6) slam_toolbox の “Failed to compute odom pose” を解決
- 原因：base_frame が base_footprint のまま等、frame名不一致
- 対策：slam_params.yaml を作り、base_frame:=base_link / odom_frame:=odom / scan_topic:=/scan に統一
  - ros2 launch slam_toolbox online_async_launch.py slam_params_file:=...

############################################
# 7) slam_toolbox を bringup に統合（運用を楽に）
- bx_bringup.yaml に slam_toolbox.enable を追加（true/falseで切替）
- bringup 起動だけで LiDAR + odom + SLAM まで立ち上がる状態に

############################################
# 8) センサー取り付け位置（TF）を実測して反映
- base_link（odom中心）基準で camera/imu/lidar の座標を計測し、cm→mに変換して tf_x/y/z に反映
- 確認：tf2_echo base_link <frame> で数値が意図通りか確認

############################################
# 9) /map の生成を確認し、地図を保存できる状態に到達
- 確認コマンド
  - ros2 topic echo /map --once
  - ros2 topic hz /map
- 保存
  - mkdir -p /workspace/ros2_ws/maps
  - ros2 run nav2_map_server map_saver_cli -f /workspace/ros2_ws/maps/map01

############################################
# 10) 実運用の走行コマンド整理（地図作成用）
- /cmd_vel を topic pub で forward/back/rotate/curve を個別に用意
- open-loop odom前提で、速度を下げて急旋回を避ける方針を整理
```

## 問題と対処

元ファイル：`phase4/problems.txt`

```text
# ============================================
# (JP) このチャットで起きた問題 / 対処法まとめ（コピペ用）
# ============================================

############################################
# 0) 目標（Phase4のゴール）
- 2D LiDARで /scan を出す
- TF: odom -> base_link -> laser を揃える
- slam_toolbox を動かして /map を publish
- map_saver_cli で map01.pgm + map01.yaml を保存

############################################
# 1) LiDARは /dev/ttyUSB0 に見えるのに /scan が出ない
[症状]
- ros2 topic list に /scan が無い
- ros2 pkg list | egrep "rplidar|sllidar" が空

[原因]
- LiDARドライバ（rplidar_ros等）が未導入/未ビルド/未起動

[対処]
- rplidar_ros を導入してビルド
  cd ~/ros2_ws/src
  git clone https://github.com/Slamtec/rplidar_ros.git -b ros2
  cd ~/ros2_ws
  colcon build --symlink-install
  source install/setup.bash
- 起動して /scan を確認
  ros2 launch rplidar_ros rplidar_a1_launch.py
  ros2 topic hz /scan

############################################
# 2) RVizが落ちる（qt.qpa.xcb / could not connect to display）
[症状]
- rviz2: could not connect to display
- Qt plugin "xcb" error

[原因]
- Docker/SSHのheadless環境でDISPLAYが無い

[対処]
- RVizなしでCLI確認（/scan, /tf, /map）
- GUIが必要ならX11を正しく通す（DISPLAYがある時のみ）

############################################
# 3) bringupにLiDARが入っておらず、1コマンドで起動できない
[症状]
- ros2 launch jetbot_bringup bx_bringup.launch.py しても /scan が出ない
- node list に /rplidar_node がいない

[原因]
- bx_bringup.launch.py が rplidar launch を include していない

[対処]
- bx_bringup.launch.py に rplidar を IncludeLaunchDescription で追加
- serial_port を /dev/ttyUSB0 または /dev/ttyLIDAR に固定
- frame_id を laser に統一

############################################
# 4) SLAMが進まない（/tf /odom が無い、odom frame does not exist）
[症状]
- ros2 run tf2_ros tf2_echo odom base_link が frame does not exist
- topic list に /odom や /tf が無い（/tf_static しかない）

[原因]
- jetbot_base_node がモータ制御専用で odom/TFを出さない設計

[対処]
- open-loop odom（cmd_vel積分）ノードを追加し、/odom と TF(odom->base_link) を publish
- jetbot_bringup 内に openloop_odom_node.py を置く場合：
  - setup.py の entry_points に openloop_odom を追加
  - package.xml に依存（rclpy, geometry_msgs, nav_msgs, tf2_ros）追加
  - bringup launch から openloop_odom を起動

############################################
# 5) slam_toolbox が Failed to compute odom pose を連発
[症状]
- [slam_toolbox]: Failed to compute odom pose

[原因]
- フレーム名不一致が典型
  例）slam_toolbox の base_frame=base_footprint だが、TFは odom->base_link のみ

[対処]
- 推奨：params yaml を作り base_frame: base_link にする（slam_params_file で指定）
- 代替：static TF で base_link->base_footprint を追加
  ros2 run tf2_ros static_transform_publisher 0 0 0 0 0 0 base_link base_footprint

############################################
# 6) ros2 launch に --ros-args -p が通らない
[症状]
- ros2 launch ... --ros-args -p ... が unrecognized

[原因]
- ros2 launch はその形式でのパラメータ上書きに向かない

[対処]
- slam_params.yaml を作って slam_params_file:=... で起動する

############################################
# 7) bringup統合後にビルド/実行が壊れる（PackageNotFound / slam_params.yaml missing）
[症状]
- PackageNotFoundError: No package metadata was found...
- install/.../config/slam_params.yaml が無い

[原因]
- configファイルの名前/配置が違う（*.fixed のまま等）
- setup.py の data_files / entry_points が未反映
- installが壊れた状態で上書きしている

[対処]
- ファイル名を正しく配置（config/slam_params.yaml など）
- setup.py を修正（openloop_odom の console_scripts を追加）
- クリーンして再ビルド
  rm -rf build install log
  colcon build --symlink-install
  source install/setup.bash

############################################
# 8) /map が出ない、map_saver が失敗
[症状]
- ros2 topic echo /map --once が待ち続ける
- map_saver_cli が Failed to spin map subscription

[原因A]
- slam_toolbox 自体が起動していない（enable=false 等）

[対処A]
- bringupに統合するなら bx_bringup.yaml に slam_toolbox.enable: true を入れる
- または別ターミナルで slam_toolbox を起動

[原因B]
- /map は出ているが、保存先ディレクトリが存在しない（/root/maps 等）

[対処B]
- 保存先を作る or workspace配下に保存
  mkdir -p /workspace/ros2_ws/maps
  ros2 run nav2_map_server map_saver_cli -f /workspace/ros2_ws/maps/map01

############################################
# 9) センサー位置変更（IMU/LiDAR/カメラ）でTFがズレる
[症状]
- 地図が歪む / scanが欠ける / 姿勢が変

[原因]
- base_link->imu / base_link->laser / base_link->camera のTFが実機と不一致

[対処]
- 実測（cm）→m変換して bx_bringup.yaml の tf_x/y/z を更新
- 確認
  ros2 run tf2_ros tf2_echo base_link imu_link
  ros2 run tf2_ros tf2_echo base_link laser
  ros2 run tf2_ros tf2_echo base_link camera_link

############################################
# 10) 最終確認（Phase4合格チェック）
- /scan が出る
  ros2 topic hz /scan
- TFが揃う
  ros2 run tf2_ros tf2_echo odom base_link
  ros2 run tf2_ros tf2_echo base_link laser
- /map が出る
  ros2 topic echo /map --once
- 保存できる
  ros2 run nav2_map_server map_saver_cli -f /workspace/ros2_ws/maps/map01
```
