# Phase 1：Docker + ROS2 環境の固定化

**目的**：Docker の外で動かしていた JetBot を、Docker の中の ROS2 Humble で動かせるようにする。

**やったこと**
- Docker イメージのタグを固定（`docker/Dockerfile.ros2-humble-base`、`Dockerfile.ros2-humble-jetbot-dev`）
- JetBot ライブラリのうちモータ制御だけを抜き出して差し替え（`docker/jetbot_motor.py`、`jetbot_robot.py`、`jetbot_init.py`）
- NumPy 2.x と apt の OpenCV の不整合を、apt の numpy に固定して解消
- 起動スクリプト `docker/run.sh`（起動中なら `docker exec` で入る）

**完了条件**
- 毎回同じ手順でコンテナを起動できる
- USB カメラを抜き差ししても `/dev/video/usb_cam` が変わらない

> 下の「作業記録」「問題と対処」は当時の記録をそのまま載せています（bash の包みやコメントの記号を外しただけで、文面は変えていません）。


## 作業記録（Robot の import まわりの問題と解決）

元ファイル：`phase1/handled_tasks.txt`

```text
================================
JetBot + ROS2 Humble 環境まとめ
問題点 と 解決策（Docker / Robot import 周り）
================================

---------------------------------
問題1: NumPy と OpenCV の不整合
---------------------------------
現象:
  from jetbot import Robot 実行時に
  - AttributeError: _ARRAY_API not found
  - ImportError: numpy.core.multiarray failed to import

原因:
  - apt の python3-opencv は NumPy 1.x 用にビルドされているのに、
  - pip でインストールされた numpy==2.x が先に読み込まれていた。
  - Jupyter / matplotlib / pandas のインストール時に、依存として
    numpy 2.x が勝手に入ってしまい、OpenCV とバイナリ不整合が発生。

解決策:
  1) Dockerfile で numpy を pip では入れない
     - apt で python3-numpy, python3-opencv をインストールする
       apt-get install -y python3-numpy python3-opencv

  2) pip で Jupyter 等を入れたあと、
     - 念のため pip の numpy をアンインストール
       pip3 uninstall -y numpy || true

  3) コンテナ内でバージョン確認
       python3 - << 'EOF'
       import numpy, cv2
       print("NumPy:", numpy.__version__)
       print("OpenCV:", cv2.__version__)
       EOF

  → NumPy 1.21.x + OpenCV 4.5.x になっていればOK

---------------------------------
問題2: from jetbot import Robot が固まる (STEP2に進まない)
---------------------------------
現象:
  python3 - << 'EOF'
  print("STEP1")
  from jetbot import Robot
  print("STEP2")
  EOF

  出力:
    STEP1
    (SparkFun Titan GPS の SyntaxWarning が出る)
    その後ずっと止まる (STEP2 が出ない)

原因:
  - jetbot/motor.py の先頭で、
      import qwiic
      addresses = qwiic.scan()
    が実行されている。
  - qwiic.scan() は I2C 上の全 Qwiic デバイスを総スキャンする重い処理。
  - Docker + ROS2 Humble 環境の I2C 状態と相性が悪く、
    qwiic.scan() が永遠に戻ってこない（ハング）。
  - robot.py も motor.py に依存しており、
    from jetbot import Robot → from .motor import Motor → qwiic.scan() 実行 → ハング。

解決策（方針）:
  - 「JetBotライブラリを丸ごと使う」のをやめ、
  - **モータ制御に必要な部分だけ**を抜き出してシンプルにする。
  - 具体的には:
      1) motor.py から qwiic と qwiic.scan() を完全に削除
      2) Adafruit_MotorHAT 前提のシンプルな Motor クラスを書く
      3) robot.py も Qwiic / GPS に触れず、Adafruit_MotorHAT + Motor だけ使うようにする
      4) __init__.py を「from .robot import Robot」だけにする

---------------------------------
解決策2の具体: motor.py / robot.py / __init__.py の差し替え
---------------------------------
1) Docker ビルドコンテキストに自作ファイルを置く:
   - jetbot_motor.py   → JetBot用シンプル Motor クラス
   - jetbot_robot.py   → JetBot用シンプル Robot クラス
   - jetbot_init.py    → __init__.py (from .robot import Robot のみ)

2) Dockerfile.ros2-humble-jetbot-dev 内で:

   # JetBot リポジトリを取得
   RUN git clone https://github.com/NVIDIA-AI-IOT/jetbot.git /opt/jetbot

   # 自作版ファイルで上書き
   COPY jetbot_motor.py /opt/jetbot/jetbot/motor.py
   COPY jetbot_robot.py /opt/jetbot/jetbot/robot.py
   COPY jetbot_init.py  /opt/jetbot/jetbot/__init__.py

   # JetBot をインストール
   RUN cd /opt/jetbot && \
       python3 setup.py install --user || python3 setup.py install

3) 自作 __init__.py の中身:
     from .robot import Robot

  → これで `from jetbot import Robot` は
     - Camera / GPS / ObjectDetection などを一切 import せず
     - motor.py / robot.py のシンプル版だけを読み込む

---------------------------------
問題3: qwiic_titan_gps.py の SyntaxWarning
---------------------------------
現象:
  - Python 3.10 で以下の警告が出る:
    SyntaxWarning: "is not" with a literal. Did you mean "!="?
      if sentence is not '':
    ...
      if not sentence.startswith('$') and index is not 0:

原因:
  - 文字列 / 数値リテラルとの比較に "is not" を使っている古いコード。

解決策:
  - qwiic_titan_gps.py を直接修正:
      if sentence is not '':
        → if sentence != '':
      if not sentence.startswith('$') and index is not 0:
        → if not sentence.startswith('$') and index != 0:

  ※これは「警告を消す」だけで、
    Robotインポートのハング問題そのものは motor.py 側の qwiic.scan() を消すことで解決する。

---------------------------------
問題4: __init__.py で Robot だけ export してよいか？
---------------------------------
質問:
  - jetbot/__init__.py が
      from .robot import Robot
    だけでも問題ない？

回答:
  - 今の用途（ROS2ノードから Robot クラスだけ使う）では **全く問題なし**。
  - Camera や ObjectDetection を将来使いたくなったら、そのときに
      from .camera import Camera
    などを __init__.py に追加すればよい。
  - 現時点では最小構成にしておく方が、安全でデバッグもしやすい。

---------------------------------
総まとめ: Robotを安定して import するためのポイント
---------------------------------
1) Dockerfile で:
   - apt の python3-numpy / python3-opencv を使う
   - pip で Jupyter 等を入れても、最後に pip版 numpy はアンインストール

2) JetBot インストール後に:
   - /opt/jetbot/jetbot/motor.py を自作のシンプル Motor に置き換え
     （qwiic.scan() や自動検出ロジックは一切使わない）
   - /opt/jetbot/jetbot/robot.py を自作のシンプル Robot に置き換え
     （Adafruit_MotorHAT + Motor のみ使用）
   - /opt/jetbot/jetbot/__init__.py を
       from .robot import Robot
     にする

3) 確認コマンド:
   python3 - << 'EOF'
   from jetbot import Robot
   r = Robot()
   print("Robot OK:", type(r))
   EOF

  → これで "Robot OK: <class 'jetbot.robot.Robot'>" と出れば、
    ROS2 ノードから安心して Robot を使える状態になっている。
```

## TF の確認手順

元ファイル：`phase1/tf_check.txt`

```text
# =========================
# TF チェック手順
# 前提：同じDockerコンテナ/同じ端末環境で実行する
# =========================

# 0) 環境セットアップ（毎回）
cd /workspace/ros2_ws/ros_ws
source /opt/ros/humble/setup.bash
source install/setup.bash
export ROS_DOMAIN_ID=0

# 1) ノード起動（別ターミナル推奨）
# Terminal A: IMUノード
ros2 run bno085_imu bno085_imu_node

# Terminal B: 静的TF（base_link -> imu_link）
ros2 run tf2_ros static_transform_publisher \
  --x 0.05 --y 0.00 --z 0.03 \
  --roll 0 --pitch 0 --yaw 0 \
  --frame-id base_link --child-frame-id imu_link

# 2) ROSグラフ確認（Terminal C）
ros2 node list
ros2 topic list | grep tf

# 3) TFが存在するか確認（数値で見る）
ros2 run tf2_ros tf2_echo base_link imu_link

# 4) /tf_static を確認（QoS指定）
ros2 topic echo /tf_static --qos-durability transient_local --once
# もし出ない場合：
ros2 topic echo /tf_static --qos-durability transient_local --qos-reliability reliable --once

# 5) TFフレーム図を作る（PDF生成）
ros2 run tf2_tools view_frames
# 生成物：frames.pdf / frames.gv（カレントに出る）

# 6) うまく見えないときのリセット（Terminal C）
ros2 daemon stop
ros2 daemon start
ros2 node list
ros2 topic list | grep tf
```
