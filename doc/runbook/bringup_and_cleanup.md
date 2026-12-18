# 起動・掃除・確認・記録の手順

BX1 を実機で動かすときの手順です。ルールは 4 つです。

- bringup の入口は `bx_bringup.launch.py` の 1 つだけ。別の launch を同時に使わない（TF の二重発行やデバイスの取り合いが起きる）
- bringup を同時に 2 回起動しない。迷ったら掃除してから 1 回だけ起動する
- 止めるときは必ず Ctrl+C。Ctrl+Z を使うとプロセスが残る
- ターミナルを 2 つ使うのはよいが、同じ launch を 2 回起動しない

## 1. 初回だけ：udev の設定（ホスト側）

カメラと LiDAR を固定名にします。ルールは `docker/udev/`、手順は `docker/udev/setup.txt`。

```bash
sudo usermod -aG video jetbot
sudo usermod -aG dialout jetbot
sudo cp docker/udev/99-video-cam.rules docker/udev/99-jetbot-lidar.rules /etc/udev/rules.d/
sudo udevadm control --reload-rules && sudo udevadm trigger
```

## 2. イメージを作る（ホスト側、`docker/` で）

```bash
make run1   # ros2-humble-base
make run2   # ros2-humble-jetbot-dev
```

## 3. コンテナに入る

```bash
cd docker
make in     # = BRIO_DEV=/dev/video/usb_cam ./run.sh（起動中なら docker exec で入る）
make exec   # 2 つ目のターミナル
```

`run.sh` はホストの `/home/jetbot/place` をコンテナの `/workspace/ros2_ws` にマウントし、カメラ・LiDAR・I2C を 1 つずつ渡します。

## 4. bringup と確認（コンテナ内）

```bash
ros2 launch jetbot_bringup bx_bringup.launch.py
# 別のターミナルで
bash scripts/check.sh        # トピック・TF・ノードの重複を確認する preflight
```

パラメータを 1 つずつ確かめるときは [param_checklist.md](param_checklist.md)。

手で動かす（`scripts/command.sh` に例あり）：

```bash
ros2 topic pub /cmd_vel geometry_msgs/msg/Twist "{linear: {x: 0.6}, angular: {z: 0.0}}" -r 20
```

## 5. 掃除（おかしくなったら）

```bash
sudo pkill -f ros2 ; ros2 daemon stop
rm -rf ~/.ros/log
ros2 daemon start
```

カメラが使用中で開けないときは `scripts/kill.sh`（`/dev/video0` を使っているプロセスを止める）。
JetBot 標準の Docker 環境に戻したいときは `scripts/jetbot_docker_revive.sh`。

## 6. rosbag

- 録画：`ros2 bag record /scan /imu/data /odom /odometry/filtered /tf /tf_static -o <名前>`
- 再生：bringup を止めてから `ros2 bag play <bag_dir>`

## 7. 地図を作って保存する手順

元ファイル：`map_order.txt`

```text
### Step 1: bringupを起動（Docker内 ターミナル1）
ros2 launch jetbot_bringup bx_bringup.launch.py
# 別ターミナルで確認
ros2 topic list | grep -E "scan|odom|imu|tf"

/scan、/odom、/imuが出ていればOK。

### Step 2: slam_toolboxを起動（Docker内 ターミナル2）
ros2 launch slam_toolbox online_async_launch.py   slam_params_file:=/workspace/ros2_ws/ros_ws/src/jetbot_bringup/config/mapper_params.yaml   use_sim_time:=false

### Step 3: rosbagの録画開始（Docker内 ターミナル3）
ros2 bag record \
  /scan \
  /odom \
  /tf \
  /tf_static \
  /map \
  /imu \
  /cmd_vel \
  -o /root/bags/mapping_$(date +%Y%m%d_%H%M%S)

### Step 4: JetBotを手動走行させてマッピング （Docker内 ターミナル4）
ros2 run teleop_twist_keyboard teleop_twist_keyboard \
  --ros-args -r /cmd_vel:=/cmd_vel

### Step 5: マップを保存（Docker内 ターミナル5）
ros2 run nav2_map_server map_saver_cli \
  -f /root/maps/my_map \
  --ros-args -p save_map_timeout:=5.0

ls -la /root/maps/
# my_map.pgm（画像）と my_map.yaml（メタデータ）が生成される

rosbag録画をCtrl+Cで停止。

# ターミナル1: RViz2起動
source /opt/ros/humble/setup.bash
export ROS_DOMAIN_ID=0
rviz2

# ターミナル2: rosbag再生
ros2 bag play ~/bags/mapping_XXXXXXXX_XXXXXX \
  --clock \
  -r 0.5

### Step 7: マップ品質チェック
# ホストOSでpgmファイルを確認
eog ~/maps/my_map.pgm   # または
gimp ~/maps/my_map.pgm
```

**合格基準：**
```
✅ 壁がシャープ（1〜2px幅）
✅ 走行エリアに黒いノイズ点がない
✅ ループ部分の壁がずれていない（閉合誤差 < 10cm相当）
✅ 未知域（グレー）が走行エリアにほぼない
❌ 上記に問題があればStep 4からやり直し



### 全体フロー
```
[Docker内]
  Step1: bx_bringup.launch.py
    ↓
  Step2: slam_toolbox（online_async）
    ↓
  Step3: ros2 bag record 開始
    ↓
  Step4: teleop で手動走行（ループ走行）
    ↓
  Step5: map_saver_cli で保存 → bag録画停止

[ホストOS]
  Step6: rviz2 + ros2 bag play で再生確認
    ↓
  Step7: pgm目視チェック → OK → Phase 6へ
```
