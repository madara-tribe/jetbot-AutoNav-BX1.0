# Phase 2：JetBot を ROS2 ロボットとして起動

**目的**：ベース・IMU・カメラ・TF を 1 回の bringup で起動し、`/cmd_vel` で動かす。

**やったこと**
- DDS を UDPv4 に固定（`FASTDDS_BUILTIN_TRANSPORTS=UDPv4`）
- `jetbot_base_node`：`/cmd_vel` → 左右モータの PWM
- BNO085 の IMU ノード（I2C）と `base_link → imu_link` の static TF
- v4l2_camera と `base_link → camera_link` の static TF
- bringup を `bx_bringup.launch.py` の 1 つに統一

**完了条件**
- `/cmd_vel` で確実に動く
- `/cmd_vel /imu/data /image_raw /camera_info /tf_static` が出る
- ノードの増殖や残骸が出ても掃除の手順で戻せる

> 下の「作業記録」「問題と対処」は当時の記録をそのまま載せています（bash の包みやコメントの記号を外しただけで、文面は変えていません）。


## 作業記録

元ファイル：`phase2/handled_tasks.txt`

```text
# ============================================================
# Phase 2 Setup Summary (BX / JetBot ROS2 in Docker)
#  - What we did in this chat to finish Phase 2
#  - Copy/paste friendly checklist (JP)
# ============================================================

========================================
Phase 2 セットアップ作業まとめ
========================================

[前提]
- 実行環境: Dockerコンテナ内（Jetson）
- 目的: base + IMU + camera + TF を bringup で1コマンド起動し、Phase 3へ進む

------------------------------------------------------------
1) DDS安定化（FastDDS SHM回避 → UDPv4固定）
------------------------------------------------------------
目的:
- RTPS_TRANSPORT_SHM Error 等で通信が不安定になるのを回避
やったこと:
- 環境変数で UDPv4 のみ使用
  export FASTDDS_BUILTIN_TRANSPORTS=UDPv4
- Docker起動(run.sh)に -e FASTDDS_BUILTIN_TRANSPORTS=UDPv4 を入れる
- コンテナ内 ~/.bashrc にも追記して固定

------------------------------------------------------------
2) JetBot base を /cmd_vel で動かす（2-2 / 2-3）
------------------------------------------------------------
目的:
- “動かない原因” が /cmd_vel なのか PWM不足なのかを切り分け
やったこと:
- base起動
  ros2 run jetbot_base jetbot_base_node --ros-args -p max_pwm:=0.40 -p turn_gain:=0.60
- /cmd_vel を連続 publish（timeout回避）
  ros2 topic pub /cmd_vel geometry_msgs/msg/Twist "{linear: {x: 1.0}, angular: {z: 0.0}}" -r 20
- max_pwm=0.20 だと “唸るだけ” になり得るため、0.40で実走確認

------------------------------------------------------------
3) IMU(BNO085)起動 + frame_id確認（2-4）
------------------------------------------------------------
目的:
- Phase 3でIMUを使える状態にする（topic + frame名整合）
やったこと:
- 起動
  ros2 launch bno085_imu imu_with_tf.launch.py
- 確認
  ros2 topic echo /imu/data --once
  -> header.frame_id が imu_link になっていることを確認

------------------------------------------------------------
4) TF整備（base_link / imu_link / camera_link）
------------------------------------------------------------
目的:
- IMU/Cameraの frame と TF を一致させる
やったこと:
- IMU側: imu_with_tf.launch.py が base_link->imu_link を出す前提で整合
- Camera側: base_link->camera_link を静的TFで publish
  ros2 run tf2_ros static_transform_publisher \
    --x 0.10 --y 0 --z 0.10 --yaw 0 --pitch 0 --roll 0 \
    --frame-id base_link --child-frame-id camera_link
- 確認
  ros2 run tf2_ros tf2_echo base_link imu_link
  ros2 run tf2_ros tf2_echo base_link camera_link
※tf2_echo の “Invalid frame ID” は起動直後の待機表示のことが多い（後で変換が出ればOK）

------------------------------------------------------------
5) カメラを ROS2 topic にする（/image_raw）
------------------------------------------------------------
目的:
- Phase 3の画像処理/推論へ進むため /image_raw を出す
やったこと:
- /dev/video0 の存在確認
  ls -la /dev/video*
- v4l2_camera をコンテナ内に導入
  sudo apt-get update
  sudo apt-get install -y ros-humble-v4l2-camera
- 起動確認（単体）
  ros2 run v4l2_camera v4l2_camera_node --ros-args \
    -p video_device:=/dev/video0 \
    -p camera_frame_id:=camera_link
- bringupで落ちる場合:
  - image_size の型例外 → launchから image_size を外して回避（Option 1）
  - busy(16) → /dev/video0 を掴むPIDを止める

------------------------------------------------------------
6) bringup パッケージ作成（Phase 2のゴール）
------------------------------------------------------------
目的:
- 1コマンドで base + IMU + camera + TF を同時起動
やったこと:
- jetbot_bringup を作成し、以下をまとめて起動:
  - jetbot_base (cmd_vel)
  - bno085_imu (imu/data + tf)
  - v4l2_camera_node (/image_raw + /camera_info)
  - camera_static_tf (base_link->camera_link)

起動:
  ros2 launch jetbot_bringup bx_bringup.launch.py

------------------------------------------------------------
7) ノード重複/残骸の掃除（安定化）
------------------------------------------------------------
症状:
- ros2 node list で同名ノードが増殖（不安定化 / busyの原因にもなり得る）
やったこと:
- 残プロセス停止 + daemonリセット + ~/.ros掃除
  sudo pkill -f jetbot_base_node || true
  sudo pkill -f bno085_imu_node || true
  sudo pkill -f static_transform_publisher || true
  sudo pkill -f v4l2_camera_node || true
  ros2 daemon stop
  rm -rf ~/.ros/daemon ~/.ros/log
  ros2 daemon start

------------------------------------------------------------
8) Phase 2 最終チェック（合格条件）
------------------------------------------------------------
bringup中にこれが全部通れば Phase 2 完了:
  ros2 topic list | egrep -i "cmd_vel|imu|image|camera|tf"
  ros2 topic echo /imu/data --once
  ros2 topic echo /image_raw --once
  ros2 run tf2_ros tf2_echo base_link imu_link
  ros2 run tf2_ros tf2_echo base_link camera_link

期待:
- /cmd_vel /imu/data /image_raw /camera_info /tf_static が存在
- imu frame_id=imu_link、image frame_id=camera_link
- TFが取れる

========================================
----------------------------
[Copy/Paste] Phase 2 Quick Run
----------------------------
# 1) Bringup 起動
ros2 launch jetbot_bringup bx_bringup.launch.py

# 2) 最終チェック（別ターミナルで）
ros2 topic list | egrep -i "cmd_vel|imu|image|camera|tf"
ros2 topic echo /imu/data --once
ros2 topic echo /image_raw --once
ros2 run tf2_ros tf2_echo base_link imu_link
ros2 run tf2_ros tf2_echo base_link camera_link
```

## 問題と対処

元ファイル：`phase2/problems.txt`

```text
# ============================================================
# BX / JetBot ROS2 (Docker) Troubleshooting Summary
#  - Problems occurred
#  - What happened (symptoms / typical errors)
#  - Solutions (copy & paste)
#
# JP + EN bilingual
# ============================================================

========================
[JP] 発生した問題と解決
========================

(1) JetBotが動かない / 音だけする
  現象:
    - jetbot_base_node は起動するが動かない
    - /cmd_vel が来ていない or PWMが弱すぎて静止摩擦に負ける
  典型ログ:
    - cmd_vel timeout -> stop
    - Publisher count: 0 ( /cmd_vel )
  解決:
    A) /cmd_vel を連続送信して切り分け
       ros2 topic pub /cmd_vel geometry_msgs/msg/Twist "{linear: {x: 1.0}, angular: {z: 0.0}}" -r 20
    B) max_pwm を上げる（例: 0.40）で動作確認
       ros2 run jetbot_base jetbot_base_node --ros-args -p max_pwm:=0.40 -p turn_gain:=0.60

(2) FastDDS SHM エラーで通信が不安定（Docker内）
  現象:
    - RTPS_TRANSPORT_SHM Error / open_and_lock_file failed など
    - topic は見えるが届かない、などが起き得る
  解決:
    - SHMを避け UDPv4 のみ使用
      export FASTDDS_BUILTIN_TRANSPORTS=UDPv4
    - Docker起動時にも環境変数を渡す（run.sh / docker run -e）

(3) bringup で v4l2_camera が見つからない
  現象:
    - "package 'v4l2_camera' not found"
  解決:
    - コンテナ内でインストール
      sudo apt-get update
      sudo apt-get install -y ros-humble-v4l2-camera

(4) bringup で v4l2_camera が落ちる（image_size 型例外）
  現象:
    - InvalidParameterTypeException: parameter 'image_size' ...
  解決:
    - launch から image_size パラメータを外す（Option 1）
      ※YAMLで正しい型 (integer_array) を渡す方法も可

(5) カメラが busy (16) で起動失敗
  現象:
    - Buffer failure on capture start: Device or resource busy (16)
  解決:
    - /dev/video0 を掴んでいるPIDを特定して止める
      sudo fuser -v /dev/video0 || true
      sudo kill -INT <PID>; sleep 1
      sudo kill -TERM <PID>; sleep 1
      sudo kill -KILL <PID>
    - Jetson側で握りっぱなしなら（ホスト側で）
      sudo systemctl restart nvargus-daemon

(6) 同名ノードが増殖 / ROSグラフが汚れる → 不安定化
  現象:
    - ros2 node list で同名が複数 (jetbot_base_node が3〜4個等)
    - 起動/停止後に残骸が残る
  解決:
    - 残プロセスの掃除 + ROS daemon リセット
      sudo pkill -f jetbot_base_node || true
      sudo pkill -f bno085_imu_node || true
      sudo pkill -f static_transform_publisher || true
      sudo pkill -f v4l2_camera_node || true
      ros2 daemon stop
      rm -rf ~/.ros/daemon ~/.ros/log
      ros2 daemon start

(7) TF echo で "Invalid frame ID" が出る
  現象:
    - tf2_echo の最初に "frame does not exist" が出ることがある
  実態:
    - 起動直後の待機表示の場合が多い（後続で変換が表示されるならOK）
  対応:
    - 少し待って再実行 / ros2 daemon リセット
    - TFがpublishされていることを /tf_static で確認

-------------------------
Phase 2 最終チェック（OK判定）
-------------------------
bringup中に以下が揃えば Phase 2 完了:
  - /cmd_vel, /imu/data, /image_raw, /tf_static が出る
  - /imu/data の frame_id = imu_link
  - /image_raw の frame_id = camera_link
  - base_link->imu_link, base_link->camera_link のTFが取れる

参考（実際に確認できたログ例）:
  /camera_info /cmd_vel /image_raw /imu/data /imu/mag /tf_static が存在し、
  /imu/data と /image_raw が取得でき、TFも取得できた。  (ログ参照)

========================
[EN] Problems & Solutions
========================

(1) JetBot does not move (only buzzing sound)
  Symptoms:
    - jetbot_base_node runs, but robot doesn't move
    - /cmd_vel not published, or PWM too small to overcome static friction
  Typical signs:
    - cmd_vel timeout -> stop
    - Publisher count: 0 on /cmd_vel
  Fix:
    A) Publish cmd_vel continuously (20Hz) to test
       ros2 topic pub /cmd_vel geometry_msgs/msg/Twist "{linear: {x: 1.0}, angular: {z: 0.0}}" -r 20
    B) Increase max_pwm (e.g., 0.40)
       ros2 run jetbot_base jetbot_base_node --ros-args -p max_pwm:=0.40 -p turn_gain:=0.60

(2) FastDDS SHM errors causing unstable intra-host comms (Docker)
  Symptoms:
    - RTPS_TRANSPORT_SHM Error / open_and_lock_file failed
  Fix:
    - Disable SHM path by forcing UDPv4 only:
      export FASTDDS_BUILTIN_TRANSPORTS=UDPv4
    - Also pass env into container (docker run -e ...)

(3) v4l2_camera package missing in bringup
  Symptoms:
    - "package 'v4l2_camera' not found"
  Fix (inside container):
    sudo apt-get update
    sudo apt-get install -y ros-humble-v4l2-camera

(4) v4l2_camera crashes due to parameter type mismatch (image_size)
  Symptoms:
    - InvalidParameterTypeException for 'image_size'
  Fix:
    - Remove image_size from launch (Option 1)
    - Or provide correct typed YAML (integer_array) (Option 2)

(5) Camera busy (16) on launch
  Symptoms:
    - "Device or resource busy (16)"
  Fix:
    - Find and stop the process holding /dev/video0:
      sudo fuser -v /dev/video0 || true
      sudo kill -INT <PID>; sleep 1
      sudo kill -TERM <PID>; sleep 1
      sudo kill -KILL <PID>
    - If Jetson Argus is stuck (run on host):
      sudo systemctl restart nvargus-daemon

(6) Duplicate node names / stale ROS graph → instability
  Symptoms:
    - Multiple identical node names reported by ros2 node list
  Fix:
    - Kill leftover processes + reset ROS2 daemon cache:
      sudo pkill -f jetbot_base_node || true
      sudo pkill -f bno085_imu_node || true
      sudo pkill -f static_transform_publisher || true
      sudo pkill -f v4l2_camera_node || true
      ros2 daemon stop
      rm -rf ~/.ros/daemon ~/.ros/log
      ros2 daemon start

(7) tf2_echo prints "Invalid frame ID" initially
  Reality:
    - Often just "waiting" output right after startup (if transform prints after, it's OK)
  Fix:
    - Wait a bit and retry / reset daemon / check /tf_static

-------------------------
Phase 2 Final Checklist (Pass criteria)
-------------------------
During bringup, confirm:
  - Topics: /cmd_vel, /imu/data, /image_raw, /tf_static exist
  - /imu/data header.frame_id == imu_link
  - /image_raw header.frame_id == camera_link
  - tf2_echo base_link->imu_link and base_link->camera_link works


========================
[Copy/Paste] Phase 2 Final Check Commands
========================
# Start bringup (inside container)
ros2 launch jetbot_bringup bx_bringup.launch.py

# In another terminal (inside container), verify:
ros2 topic list | egrep -i "cmd_vel|imu|image|camera|tf"
ros2 topic echo /imu/data --once
ros2 topic echo /image_raw --once
ros2 run tf2_ros tf2_echo base_link imu_link
ros2 run tf2_ros tf2_echo base_link camera_link

# Note: If you used Ctrl+Z earlier, use Ctrl+C instead, or cleanup stopped jobs:
# jobs; kill %1; kill %2
```
