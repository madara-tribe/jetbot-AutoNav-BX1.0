# Phase 3：センサ品質の安定化（カメラ・IMU・rosbag）

**目的**：センサを本番で使える状態にする。

**やったこと**
- カメラ配信の安定化（約 30Hz）
- カメラの校正（K/D）を `/root/.ros/camera_info/uvc_camera.yaml` に反映
- rosbag の録画・再生の正しい手順を決めた（対象：`/image_raw /camera_info /imu/data /tf_static`、止めるのは Ctrl+C）
- udev でカメラを固定名にする手順（下の PDF）

**完了条件**
- 画像のトピックが約 30Hz で安定
- camera_info に K/D が入っている
- rosbag の録画と再生が壊れずに再現できる

udev の設定の流れ：[phase3_udev_setup_flow.pdf](phase3_udev_setup_flow.pdf)

> 下の「作業記録」「問題と対処」は当時の記録をそのまま載せています（bash の包みやコメントの記号を外しただけで、文面は変えていません）。


## 作業記録（1）最初の進め方

元ファイル：`phase3/handled_tasks_1.txt`

```text
# ============================================================
# Phase 3 Setup Summary (JetBot / ROS2 Humble in Docker)
# - USB camera stable streaming
# - TF setup
# - rosbag record/play
# - Camera calibration (ROS camera_info YAML)
#
# NOTE:
# - Replace paths/users if your environment differs.
# - Commands are grouped by purpose.
# ============================================================


############################################
# 0) Phase3 ゴール（完了条件）
- /camera/image_raw が安定（~30Hz）
- TF: base_link -> camera_link が成立
- キャリブ YAML を永続パスに置き、/camera/camera_info の K/D がゼロじゃない
- rosbag record & play が再現可能（metadata.yamlあり、Count>0）

############################################
# 1) ホスト側: USBカメラを固定パス化（udev）
# 1-1) カメラ情報確認
v4l2-ctl --list-devices
lsusb
udevadm info -a -n /dev/video0 | egrep -n "idVendor|idProduct|serial|index|product"

# 1-2) ルール作成（xxxx/yyyyを置換）
cat > 99-usb-cam.rules <<'RULE'
SUBSYSTEM=="video4linux", KERNEL=="video[0-9]*", \
  ATTRS{idVendor}=="xxxx", ATTRS{idProduct}=="yyyy", \
  SYMLINK+="video/usb_cam", GROUP="video", MODE="0660"
RULE

sudo cp 99-usb-cam.rules /etc/udev/rules.d/
sudo udevadm control --reload-rules
sudo udevadm trigger

# 1-3) 固定パス確認
ls -l /dev/video/usb_cam
readlink -f /dev/video/usb_cam

# 1-4) 権限（videoグループ）
sudo usermod -aG video jetbot
# ※反映には logout/login or reboot が必要

############################################
# 2) Docker起動: カメラを --device で渡す（/dev 丸ごとbind禁止）
# 2-1) コンテナ起動（例）
BRIO_DEV=/dev/video/usb_cam
BRIO_REAL=$(readlink -f "$BRIO_DEV")

docker run -d --name jetbot_ros2 \
  --net=host --ipc=host --pid=host \
  --privileged --restart unless-stopped \
  --device "$BRIO_REAL:/dev/video0" \
  --device /dev/i2c-1 \
  --group-add video \
  -v /home/jetbot/place:/workspace/ros2_ws \
  ros2-humble-jetbot-dev sleep infinity

# 2-2) コンテナ内で固定名を作る
docker exec jetbot_ros2 bash -lc 'ln -sf /dev/video0 /dev/video-cam; ls -l /dev/video0 /dev/video-cam'

# 2-3) コンテナに入る（2ターミナル目以降もこれ）
docker exec -it jetbot_ros2 bash

############################################
# 3) コンテナ内: カメラ動作確認（v4l2）
ls -l /dev/video0 /dev/video-cam
v4l2-ctl -d /dev/video-cam --list-formats-ext

############################################
# 4) launch: v4l2_camera + TF（本番固定: YUYV 640x480）
# 4-1) 起動（キャリブYAMLは後で指定）
ros2 launch jetbot_bringup usb_cam_v4l2.launch.py

# 4-2) トピック確認（別ターミナル）
ros2 topic list | grep camera
ros2 topic hz /camera/image_raw

# 4-3) TF確認
ros2 run tf2_tools view_frames
# frames.pdf を確認（base_link -> camera_link が繋がる）

############################################
# 5) キャリブレーション（ホストPCで実行OK）
# 5-1) 640x480で画像を撮影（例: camera_capture_gui_640x480.py）
python3 camera_capture_gui_640x480.py --camera /dev/video0 --width 640 --height 480 --fourcc YUYV --fps 30 --out ./captures

# 5-2) OpenCV校正（ホストPC）
python3 cam_calibrate_intrinsics.py --glob "captures/*.png"
# => calib_result.yaml が出る

# 5-3) calib_result.yaml を ROS camera_info YAML に変換（uvc_camera.yaml）
# ※本チャットでは、K/DをROS形式にして /workspace/.../calib/uvc_camera.yaml に配置する流れを採用

# 5-4) コンテナ内 永続パスへ配置
mkdir -p /workspace/ros2_ws/ros_ws/calib
cp uvc_camera.yaml /workspace/ros2_ws/ros_ws/calib/uvc_camera.yaml

# 5-5) launch で反映（file:/// は必須）
ros2 launch jetbot_bringup usb_cam_v4l2.launch.py \
  camera_info_url:=file:///workspace/ros2_ws/ros_ws/calib/uvc_camera.yaml

# 5-6) 反映確認（K/Dがゼロじゃない）
ros2 topic echo --once /camera/camera_info

############################################
# 6) rosbag（録画 / 再生）
# 6-1) 録画（10〜30秒→Ctrl+Cで正常終了→sync）
rm -rf bag_cam_tf_calib
ros2 bag record -o bag_cam_tf_calib \
  /camera/image_raw /camera/camera_info /tf /tf_static
# STOP: Ctrl+C
sync

# 6-2) bag確認（metadata.yaml あり、Count>0）
ls -lah bag_cam_tf_calib
ros2 bag info bag_cam_tf_calib

# 6-3) 再生（※実カメラlaunchは止めてからが安定）
ros2 bag play -s sqlite3 bag_cam_tf_calib

# 6-4) 再生確認（別ターミナル）
ros2 topic hz /camera/image_raw
ros2 topic echo --once /camera/camera_info

############################################
# 7) 安全な停止ルール（重要）
- ros2 launch / ros2 bag record は Ctrl+C で止める（Ctrl+Z禁止）
- rosbag録画中に kill/fuser を使わない（metadataが壊れる）
- カメラがbusyなら fuser/lsof で確認して解放してから再起動する
```

## 作業記録（2）やり直した正しい進め方

（2）が最終的な手順です。（1）は別の launch でカメラを起動していた最初の版で、bringup を 1 つにするルールに合わないため作り直しました。

元ファイル：`phase3/handled_tasks_2.txt`

```text
# ============================================================
# a-phase3 (Correct Phase3) Setup Summary (JetBot / ROS2 Humble in Docker)
# - USB camera stable streaming (Phase2 bringup is the ONLY entry)
# - TF setup confirmed
# - rosbag record/play using Phase2 topics
# - Camera calibration YAML applied (camera_info_manager)
#
# Key difference from b-phase3:
# - DO NOT use usb_cam_v4l2.launch.py as separate camera launch
# - DO NOT use /camera/image_raw naming here
# - Use Phase2 bringup (bx_bringup.launch.py) and topics:
#   /image_raw /camera_info /imu/data /tf_static
# ============================================================


############################################
# 0) a-phase3 ゴール（完了条件）
- Phase2 bringup（bx_bringup.launch.py）を崩さずに運用できる
- /image_raw が安定（~30Hz）
- TF: base_link -> camera_link, base_link -> imu_link が成立（view_frames / tf2_echo）
- キャリブ YAML が反映され、/camera_info の K/D がゼロじゃない
- rosbag record & play が再現可能（metadata.yamlあり、Count>0）

############################################
# 1) 前提（すでに完了している想定）
- USBカメラはホストudevで固定名（例: /dev/video/usb_cam）
- Dockerは run.sh で起動し、カメラはコンテナ内 /dev/video0 に渡す
  ※ /dev を丸ごとbindしない（-v /dev:/dev はNG）
- FastDDS安定化: FASTDDS_BUILTIN_TRANSPORTS=UDPv4（run.shで固定）

############################################
# 2) コンテナ内: カメラデバイス確認（最小チェック）
ls -l /dev/video0 /dev/video-cam 2>/dev/null || true
v4l2-ctl -d /dev/video0 --list-formats-ext || true

############################################
# 3) Phase2 bringup（唯一の正しい入口）
# IMPORTANT:
# - bringupは同時に複数起動しない（defunct/busyの原因）
ros2 launch jetbot_bringup bx_bringup.launch.py

############################################
# 4) 最小チェック（別ターミナルで）
# 4-1) ノード/トピック
ros2 node list
ros2 topic list | egrep "cmd_vel|imu|image_raw|camera_info|tf_static"

# 4-2) 画像レート（~30Hz想定）
ros2 topic hz /image_raw

# 4-3) TF確認（どちらか）
ros2 run tf2_tools view_frames
# or
ros2 run tf2_ros tf2_echo base_link camera_link
ros2 run tf2_ros tf2_echo base_link imu_link

############################################
# 5) キャリブYAML反映（a-phase3の正）
# 目的:
# - v4l2_camera が /root/.ros/camera_info/uvc_camera.yaml を読めるようにする
#
# 5-1) YAML配置（あなたのCaleb.yamlをコピーして使う）
mkdir -p /root/.ros/camera_info
cp -f /path/to/Caleb.yaml /root/.ros/camera_info/uvc_camera.yaml
ls -l /root/.ros/camera_info/uvc_camera.yaml

# 5-2) 反映確認（K/Dがゼロではないこと）
ros2 topic echo --once /camera_info

############################################
# 6) rosbag（録画 / 再生）
# 6-1) 録画（bringup起動中に実施）
# STOP: Ctrl+C（Ctrl+Z禁止）
rm -rf bag_phase3_usb
ros2 bag record -o bag_phase3_usb \
  /image_raw /camera_info /imu/data /tf_static

# 6-2) bag確認（metadata.yamlあり、Count>0）
ls -lah bag_phase3_usb
ros2 bag info bag_phase3_usb

############################################
# 6-3) 再生（安定のため bringup を止めてから）
# 1) bringup を Ctrl+C で止める
# 2) bag play
ros2 bag play -s sqlite3 bag_phase3_usb

# 6-4) 再生中チェック（別ターミナル）
ros2 topic hz /image_raw
ros2 topic echo --once /camera_info
ros2 topic echo --once /imu/data
ros2 topic echo --once /tf_static

############################################
# 7) 安全な停止ルール（重要）
- ros2 launch / ros2 bag record は Ctrl+C で止める（Ctrl+Z禁止）
- rosbag録画中に kill/fuser を使わない（metadata破損の原因）
- bringupを多重起動しない（v4l2_cameraがdefunct化しやすい）
- 困ったら「掃除→1回だけ起動」に戻す

############################################
# 8) 掃除（復旧用テンプレ）
sudo pkill -f v4l2_camera_node || true
sudo pkill -f bno085_imu_node || true
sudo pkill -f jetbot_base_node || true
sudo pkill -f "ros2 launch jetbot_bringup bx_bringup.launch.py" || true

ros2 daemon stop
rm -rf ~/.ros/daemon ~/.ros/log
ros2 daemon start
```

## 問題と対処

元ファイル：`phase3/problems.txt`

```text
# ============================================
# (JP) このチャットで起きた問題 / 状況説明 / 解決策まとめ（コピペ用）
# ============================================

############################################
# 0) 前提（目標）
- Phase3: USBカメラ安定配信 / TF整備 / rosbag record&play / キャリブレーション
- Docker上のROS2 Humbleで、毎回同じカメラを同じパスで使う

############################################
# 1) コンテナ内で /dev/video-cam が無い・カメラが見えない
[症状/エラー例]
- ls: cannot access '/dev/video-cam': No such file or directory
- v4l2-ctl: Cannot open device /dev/video-cam

[原因]
- docker run の --device と /dev の上書き（例: -v /dev:/dev）で device node が消える
- カメラの安定パス（udev symlink）と launch の video_device が不一致

[解決]
- /dev を丸ごとbindしない（-v /dev:/dev を使わない）
- ホストのカメラを --device で渡す（/dev/video0 等）
- コンテナ内で /dev/video-cam -> /dev/video0 の symlink を作る
  ln -sf /dev/video0 /dev/video-cam

############################################
# 2) xhost: unable to open display ""（GUI系）
[症状/エラー例]
- xhost: unable to open display ""

[原因]
- headless/SSH環境で DISPLAY が空なのに xhost を実行

[解決]
- DISPLAY がある時だけX11設定をする（条件分岐）
- GUI不要ならX11は完全にスキップ

############################################
# 3) udevルールが効かない（固定パスができない）
[症状]
- /dev/video/usb_cam が出ない
- udev rules は入れたのにマッチしない

[原因]
- idVendor/idProduct の誤記、"..."混入などでルールがマッチしない
- videoデバイス権限なのに dialout を使っていた

[解決]
- lsusb / udevadm info で idVendor/idProduct を正確に取得
- MODE=0660, GROUP=video を基本にする
- usermod -aG video <user>（反映にlogout/login or reboot）

############################################
# 4) 2つ目ターミナルで入ると1つ目が落ちる
[症状]
- Terminal2で run.sh を叩くと Terminal1 が切れる

[原因]
- run.sh が毎回 docker rm -f でコンテナを作り直していた

[解決]
- 起動と入室を分離
- 既に起動中なら docker exec だけする（作り直さない）
  docker exec -it jetbot_ros2 bash

############################################
# 5) launchがTypeErrorで起動しない（image_sizeの型）
[症状/エラー例]
- InvalidParameterTypeException: image_size is integer_array, setting integer not allowed
- TypeError: got ParameterValue(...) where int/list expected

[原因]
- image_size に ParameterValue をリストで渡すなど、型が崩れていた

[解決]
- OpaqueFunctionで width/height を int に解決してから渡す
  image_size: [width, height]

############################################
# 6) 変換なしで Failed mapping device memory
[症状/エラー例]
- [v4l2_camera]: Failed mapping device memory

[原因]
- /dev/video0 が掴まれたまま（busy）
- 強制終了（kill -9 / fuser -k / docker rm -f / Ctrl+Z）でUVCが不安定化

[解決]
- 終了は Ctrl+C（Ctrl+Z禁止）
- fuser/lsof で保持プロセス確認 → 解放
- device解放は symlink 実体も含めて確実に行う
- 安定優先なら output_encoding=rgb8（変換あり）でまず進める

############################################
# 7) calibration YAML not found
[症状/エラー例]
- Unable to open camera calibration file ... not found

[原因]
- camera_info_url が指す YAML が存在しない/パスが違う

[解決]
- 永続パスに uvc_camera.yaml を置く
- launchで camera_info_url:=file:///... を指定
- /camera/camera_info の K/D がゼロじゃないことを確認

############################################
# 8) rosbagで metadata.yaml が無い / playでSQLiteエラー
[症状/エラー例]
- Could not find metadata.yaml
- SQLite error (10): disk I/O error

[原因]
- ros2 bag record を強制終了して正常終了できず、DBが不完全/破損
  （kill -9, fuser -k, docker rm -f, Ctrl+Z など）

[解決]
- rosbag停止は必ず Ctrl+C（SIGINT）→ sync
- 録画中に kill スクリプトを実行しない（rosbagを巻き込まない）
- ros2 bag info で image_raw/camera_info の Count>0 を確認
- bag再生時は実カメラを止める（混在を防ぐ）

############################################
# 9) OpenCV校正結果→ROS形式YAMLへ
[症状]
- calib_result.yaml はOpenCV形式でROSがそのまま読めない

[解決]
- ROS camera_info YAML形式（camera_matrix/data 等）に変換
- 640x480運用なら640x480で校正するのが最優先（スケール変換より確実）

############################################
# 10) Phase4（2D LiDAR + slam_toolbox）へ進む条件
- /scan（LaserScan）が出る
- TF: base_link->laser_frame がある
- odom->base_link がある（最低でも擬似オドメトリでも可）
- これが揃ったら slam_toolbox で /map を作る
```
