# Phase 1〜5 の概念の Q&A

各フェーズの意味、PWM、slam_toolbox のしくみ、open-loop odom、EKF、設定ファイルの役割など、作業中に自分で立てた質問とその答えの要約です。

元ファイル：`questions.txt`

```text
# ============================================================
# qa_summary_from_user_and_assistant.sh
# - 自分がした質問（原文そのまま）と、youの回答（要約）を bash 形式でまとめ
# ============================================================

############################################################
# 自分がした質問（一文字も変えずに）
############################################################
Q1. I recognized that each phase has these meaning. My recognition is correct?
phase1 => jetbot用のROS2のDocker環境を作るphase。具体的にはDockerの外でjetbotを操作していたがDocker内でRos2を使って操作するため、操作用のライブラリやros2を入れたDocker環境の作成。
Phase2 => jetbotとセンサーsのtfを定義し、ros2のdocker環境内でros2を使って、sensors & jetbotを操作すること。具体的にはros2でセンサーとjetbotの起動を一括で行い、センサーデータの取得とjetbotの操作を行うこと。
Phase3 =>  sensorを本番で使えるようにsettitingする。具体的にはcameraをキャリブレーションさせ、RosbagでIMUやcameraデータなどの録画・再生ができること
phase4 => SLAMと自己位置推定（Localization）の導入。具体的にはlidarを使えるようにし、地図作成技術(SLAM)のros2ライブラリのslam_toolboxを使用し、地図を作成し、保存するまで行う。
Phase5 => ekf(カルマンフィルタ)を使い、センサー情報を融合し、自己位置推定に使用する。具体的にはIMUとOdomのデータをfusionする。


Q2.Jetbotを操作するとき、PWMとは何を表し、何に使われている？
Q3. slam_toolbox以外のアルゴリズムはあるのか？jetbot_bringup
/config/slam_params.yamlはslam_toolboxのアルゴリズムで使うパラメータか？
Q4. LiDAR=> slam_toolbox => 地図作成までの過程で、Lidarはどのようなデータを取得し(画像、数値？)、どのような計算アルゴリズム（名前、方法）で地図に変換している？
Q5. Phase4でOdomにcmd_vel積分の open-loop odom を採用しているが、それは何？Odomは車輪のことで今回Odomセンサーが何からopen-loop odomでセンサーの代替をしているのか？Odomの代わりに他のセンサーではダメなのか？
Q6. phase4でのnode間のやり取りはlidarが/scanを出し、slam_toolboxが/mapを出して
「/scan -> /map」のtopicのやり取りで、地図を作成しているであってる？
q7. nav2_map_serverはslam_toolboxの機能の一つ？
q8. jetbot_base/jetbot_base/jetbot_base_node.pyのJetbotBaseNodeクラスはjetbotを操作するパラメータを扱うクラスで、jetbotのpwmとかの値を変えたいときはこのクラスの値を変更する？
q9. rplidar_rosパッケージはPrLidar専用のros2パッケージ？
q10. Rosbagで取得したデータをDockerの外でRviz で見ることはできないのか？
q11. phase5 のelfのlocalizationの結果をrzivで可視化できないのか？それはphase6でやる？

q12.phase5ではOdom とimuをfusionしてekf に統合した？imuとOdomは単体では使わないか？
q13. openloop_odom の距離スケールを合わせるための一般的な方法をまとめてくれ
Q14. Ekf のlinear_scale / angular_scale とは？
q15. Phase5 でOdomはekfに統合されたが、openloop_odom(jetbot_bringup/jetbot_bringup/openloop_odom_node.py)は使ってない？
q16. openloop_odom(jetbot_bringup/jetbot_bringup/openloop_odom_node.py)のOpenLoopOdomクラスはcmd_vel積分をしている？これは何の値をもとに積分して最終的に何を計算しる？
q17.jetbot_bringup_packageのconfig/bx_bringup.yamlの役割は？ま他config内のekf_publish_tf_true.yaml/ekf.yamlの役割を教えて。

############################################################
# youの回答（要約）
############################################################
Q1（Phase理解）
- ほぼ正しい。補足:
  - Phase4は主に mapping（地図作成）。
  - “map上での自己位置推定（localization）+Nav2”を本格化するのはPhase6が自然。
  - Phase5のEKFは主に odomフレーム内の推定安定化（/odometry/filtered）。

Q2（PWM）
- PWM=Pulse Width Modulation（パルス幅変調）。
- モーター出力（速度/トルク）制御に使う。
- /cmd_vel → 左右モーター出力（PWM相当）へ変換される。

Q3（slam_toolbox以外 / slam_params.yaml）
- 2D SLAM/Localizationの例: Cartographer, RTAB-Map, AMCL（SLAMではなく既存地図上の自己位置推定）など。
- jetbot_bringup/config/slam_params.yaml は slam_toolbox 用のパラメータ（scan_topic等）。

Q4（LiDARデータ→地図）
- LiDARは画像ではなく、角度ごとの距離配列（LaserScan）という数値データを取得。
- slam_toolboxは scan matching + pose graph + loop closure 等で姿勢を推定し、
  occupancy grid（占有格子地図）として /map を更新する。

Q5（open-loop odom）
- open-loop odomはセンサーではなく推定器。
- /cmd_vel を時間積分して「進んだはず」を推定して /odom を出す。
- 滑り/摩擦変化でズレる。代替はエンコーダ、VO/VIO、LiDAR odom等。

Q6（/scan -> /map の理解）
- 大枠OK。ただし正確には /scan + TF（odom->base_link, base_link->laser）を用いて /map を生成。
- slam_toolboxは通常 map->odom TF も出す。

q7（nav2_map_server）
- slam_toolboxとは別物。保存済み地図（map.yaml/pgm）を読み込んで /map を配信するサーバ。

q8（JetbotBaseNodeとPWM）
- JetbotBaseNodeは /cmd_vel → モーター出力（PWM相当）への変換に関わる。
- まずは設定/パラメータで調整、無理なら変換ロジック（コード）を修正するのが安全。

q9（rplidar_ros）
- RPLiDAR専用のROS2ドライバ。LiDARと通信し /scan をpublishする。

q10（rosbagをDocker外でRViz）
- 可能。ホスト側にもROS2があり、bagのメッセージ型が解釈できることが条件。
- ros2 bag play + rviz2 で表示できる（独自msgがあればそのパッケージも必要）。

q11（Phase5の可視化）
- Phase5でも /odometry/filtered やTFはRVizで可視化可能（Odometry/TF表示）。
- map上の自己位置の意味が強くなるのはPhase6（AMCL等）で map->odom が安定してから。

q12（EKFで統合した？単体は？）
- /odom と /imu/data を入力として EKFで /odometry/filtered を生成。
- rawトピックは残る。後段は filtered を使うのが安定。

q13（距離スケール合わせ一般手法）
- 低速・一定時間で直進/回転し、実測距離/角度と /odom 増分を比較。
- linear_scale = 実測m / odom増分m、angular_scale = 実測角 / odom推定角。
- 複数回で平均、床条件を揃える。

Q14（linear_scale / angular_scale とは？）
- EKFのパラメータではなく、openloop_odom（cmd_vel積分ノード）の補正係数。
- v = v_cmd * linear_scale、w = w_cmd * angular_scale のように補正して /odom を現実に近づける。
- 結果的にEKFにも効く。

q15（openloop_odomは使ってない？）
- 使っている。openloop_odom が /odom を作り、それをEKFが入力として使う（置き換えるまでは必須）。

q16（OpenLoopOdomは何を積分して何を計算？）
- /cmd_vel の linear.x と angular.z を dt で積分して x,y,yaw を更新。
- /odom（nav_msgs/Odometry）をpublish（設定により odom->base_link TFもpublish）。

q17（bx_bringup.yaml / ekf yaml の役割）
- bx_bringup.yaml: bringup全体の“設定の親”（何を起動し、各ノードに何を渡すか）。
  LiDAR/IMU/openloop_odom/slam_toolbox/EKFのenableやパラメータを一元管理。
- ekf.yaml / ekf_publish_tf_true.yaml: robot_localization(EKF)の設定。
  主差分は publish_tf（TFを誰が出すか）で、TF一本化では EKF publish_tf=true を採用する。
```
