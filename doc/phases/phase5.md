# Phase 5：センサフュージョン（robot_localization の EKF）と仕上げ（Phase 5.5）

**目的**：open-loop odom と IMU を EKF で融合し、`/odometry/filtered` を作る。

**やったこと**
- `ekf_node` で `/odom` と `/imu/data` を融合 → `/odometry/filtered`（約 30Hz）
- TF の発行を EKF に一本化（openloop_odom は `publish_tf: false`）
- `linear_scale` / `angular_scale` を実測で校正（1.0m 走行 → 0.12、90° 旋回 → 0.52）
- 起動前のチェック（`scripts/check.sh`）を運用に入れた

**Phase 5.5（Nav2 の前の仕上げ）**
- 各ノードのバグ修正（中点法での積分、共分散の全成分の設定、I2C ロックのタイムアウト、時計を `get_clock()` に統一など）
- パラメータを実測で固定（`min_pwm 0.25`、IMU の共分散は静止 653 サンプル × 安全係数 5、SLAM の `min_travel_dist 0.10` など）
- Plan B VIO：odom の向きを IMU の yaw で直接補正する機能を追加（`use_imu_yaw`）
- 確認の一覧：[../runbook/param_checklist.md](../runbook/param_checklist.md)

**完了条件**
- `/odometry/filtered` が約 30Hz で安定
- TF：`map → odom → base_link → {imu_link, laser, camera_link}`

> 下の「作業記録」「問題と対処」は当時の記録をそのまま載せています（bash の包みやコメントの記号を外しただけで、文面は変えていません）。


## 作業記録

元ファイル：`phase5/handled_tasks.txt`

```text
# ============================================================
# handled_tasks.txt  (Phase5 作業内容まとめ / JetBot + LiDAR + BNO085 + openloop_odom + EKF)
# - このチャット内で実施・確定した作業内容を bashコメント形式で整理
# - 目的: Phase6へ進む前提となる「起動・センサー・TF・EKF・調整パラメータ」の土台を固める
# ============================================================


############################################
# 0) Phase5 ゴール（完了条件）
- /scan が安定して publish
- /imu/data が publish
- /odom が publish（openloop_odom）
- EKFが起動し /odometry/filtered が publish
- TFが成立（odom->base_link, base_link->laser）
- openloop_odom に距離・角度スケールのパラメータ（linear_scale / angular_scale）が存在し調整可能
- （推奨）TFはEKFに一本化（openloop_odom publish_tf=false, EKF publish_tf=true）

############################################
# 1) 起動前チェック（毎回）
# bringup起動後に同じコンテナ内で実行
bash preflight_check.sh

# 期待:
# - /scan /imu/data /odom /odometry/filtered が存在し、hzが取れる
# - TF sanity: odom->base_link / base_link->laser が OK

############################################
# 2) bringup の安定化（/scan不安定対策）
# - 環境によって rplidar が /start_motor を要求するケースがあるため
#   bringup側で /start_motor を自動呼び出しする対策を導入
#
# チェック:
ros2 topic hz /scan
ros2 topic echo /scan --once

############################################
# 3) IMUトピックの統一
# - BNO085 は /imu ではなく /imu/data が正
ros2 topic hz /imu/data
ros2 topic echo /imu/data --once

############################################
# 4) EKF（robot_localization）を常用（/odometry/filtered を基準に）
# 起動後チェック:
ros2 topic hz /odometry/filtered
ros2 topic echo /odometry/filtered --once

############################################
# 5) TF一本化（推奨: EKFに統一）
# openloop_odom はTFを出さない
ros2 param get /openloop_odom_node publish_tf

# EKFがTFを出す
ros2 param get /ekf_filter_node publish_tf

# TFが取れるか確認
ros2 run tf2_ros tf2_echo odom base_link
ros2 run tf2_ros tf2_echo base_link laser

############################################
# 6) openloop_odom の距離スケール調整（パラメータ化）
# 目的:
# - cmd_vel積分の距離スケールが実測とズレるため、係数で調整可能にする
#
# パラメータが見えるか:
ros2 param list /openloop_odom_node | grep -E "scale|linear|angular"

# 値の確認/変更（例）
ros2 param get /openloop_odom_node linear_scale
ros2 param set /openloop_odom_node linear_scale 0.17
ros2 param get /openloop_odom_node linear_scale

############################################
# 7) Phase6へ進む前の最短テスト（スケール確認）
# 低速で2秒だけ前進→ odom/filtered増分と実測を比較
ros2 topic echo /odom --once
ros2 topic echo /odometry/filtered --once

ros2 topic pub /cmd_vel geometry_msgs/msg/Twist "{linear: {x: 0.1}, angular: {z: 0.0}}" -r 10
sleep 2
ros2 topic pub /cmd_vel geometry_msgs/msg/Twist "{linear: {x: 0.0}, angular: {z: 0.0}}" -r 10

ros2 topic echo /odom --once
ros2 topic echo /odometry/filtered --once

# 実測距離と /odom 増分が合わない場合:
# - linear_scale を (実測m / odom増分m) に更新して再テスト

############################################
# 8) “反映されない問題”の切り分け（overlay/source）
# linear_scale が param list に出ない場合:
# - 古いビルド成果物が動いている可能性が高い
#
# 対処:
# 1) bringup停止（Ctrl+C）
# 2) colcon build + source を同じターミナルで実行
cd /workspace/ros2_ws/ros_ws
colcon build --symlink-install
source /opt/ros/humble/setup.bash
source /workspace/ros2_ws/ros_ws/install/setup.bash

# 3) bringup再起動 → param list を再確認
ros2 param list /openloop_odom_node | grep -E "scale|linear|angular"

############################################
# 9) Phase5 DONE（宣言条件）
# - linear_scale / angular_scale が param list に表示される
# - /odometry/filtered が安定publish
# - TFが成立（必要ならEKF一本化も成立）
```

## 問題と対処

元ファイル：`phase5/problem.txt`

```text
# ============================================================
# problem.txt  (このチャットで発生した問題と対処まとめ / bash形式)
# ============================================================

############################################
# 1) /scan が出ない / 起動直後に不安定
問題:
- ros2 topic hz /scan が "does not appear to be published yet" になったり、起動直後だけ不安定

原因候補:
- LiDARドライバ未起動/落ちている
- Docker内で /dev/ttyLIDAR が実デバイスに解決できていない
- rplidar環境によって /start_motor が必要

対処:
- デバイス確認: ls -l /dev/ttyLIDAR /dev/ttyUSB* ; readlink -f /dev/ttyLIDAR
- topic確認: ros2 topic list | grep scan
- bringup側で /start_motor を自動呼び出し（数秒後に service call）
- 確認: ros2 topic hz /scan ; ros2 topic echo /scan --once

############################################
# 2) IMUのtopic名の勘違い（/imu ではなく /imu/data）
問題:
- ros2 topic echo /imu が取れない

原因:
- BNO085 IMU は通常 /imu/data をpublishする

対処:
- 以降は /imu/data を基準に統一（EKFやチェックも /imu/data）
- 確認: ros2 topic hz /imu/data ; ros2 topic echo /imu/data --once

############################################
# 3) preflight_check で TF が missing と誤判定
問題:
- TFが実際は出ているのに preflight_check が "missing" と判定

原因:
- bringup直後にチェックしており、TFが揃う前にタイムアウト
- 判定ロジック/timeoutが弱い

対処:
- TFチェック前に sleep を入れる
- tf2_echo の出力（Translation/Rotation 等）を見てOK判定
- timeoutを延長して誤判定を減らす

############################################
# 4) /odometry/filtered が出ない
問題:
- /odometry/filtered が出ない、/ekf_filter_node が Node not found

原因:
- EKFが起動していない（enable/launch組込み不足）
- bringup_yaml に誤ったyaml（EKFパラメータyaml等）を渡すなど起動手順ミス

対処:
- EKFをbringupに組み込み、ekf.enable で制御
- 正しいbringup yamlで起動
- 確認:
  ros2 node list | grep ekf_filter_node
  ros2 topic hz /odometry/filtered
  ros2 topic echo /odometry/filtered --once

############################################
# 5) TF二重発行（odom->base_link）が起きやすい
問題:
- openloop_odom と EKF が両方 publish_tf=true だと TF が二重になり破綻しやすい

対処（推奨: TFをEKFに一本化）:
- openloop_odom: publish_tf=false（/odomのみ）
- EKF: publish_tf=true（odom->base_link をEKFが唯一発行）
- 確認:
  ros2 param get /openloop_odom_node publish_tf
  ros2 param get /ekf_filter_node publish_tf
  ros2 run tf2_ros tf2_echo odom base_link

############################################
# 6) openloop_odom の距離スケールが合わない（cmd_vel積分の限界）
問題:
- 実測距離と /odom の増分が大きくズレる（Nav2/localizationで破綻しやすい）

原因:
- openloop_odom は cmd_vel を積分するだけ（床/摩擦/実機速度の影響を反映しない）

対処:
- 低速・短時間の実測テストで係数を算出し、linear_scale に反映
- テスト例:
  (1) ros2 topic echo /odom --once
  (2) ros2 topic pub /cmd_vel ... (x=0.1) を2秒
  (3) ros2 topic echo /odom --once
  (4) 実測m / odom増分m で linear_scale を更新

############################################
# 7) linear_scale / angular_scale が param list に出ない（反映されない）
問題:
- ソースには declare_parameter があるのに、実行中ノードの param list に scale が出ない

原因:
- 古いビルド成果物が動いている（overlay/sourceズレ）
- build後に install/setup.bash を source していない / 別ターミナルで起動している

対処:
- bringup停止 → colcon build --symlink-install → source install/setup.bash を同一ターミナルで実施
- 確認:
  ros2 param list /openloop_odom_node | grep -E "scale|linear|angular"
- 最終的に linear_scale / angular_scale が表示され、Phase5の調整土台が完成

############################################
# 最終到達点（Phase5 DONE）
- /scan /imu/data /odom が安定
- EKFが起動し /odometry/filtered が安定publish
- TFが成立（必要ならEKFに一本化）
- openloop_odom の linear_scale / angular_scale が param list に表示され調整可能
```

## 補足：作業中の Q&A の要約

LiDAR の搭載部材、地図の評価のしかた、テストコース、EKF とは何か、TF の一本化、スケールが反映されない問題など。

元ファイル：`phase5/chat_summary_log.txt`

```text
chat_summary_phase5_log.sh
このチャットでやったことまとめ（あなたの質問 / 私の回答）
形式: bashコメントでコピペしやすいログ
------------------------------------------------------------

[1] LiDARをJetBotに載せるために買うもの
USER: JetBotにLiDARを載せるとき、買うべき装備は？
ASSISTANT:
 - LiDAR本体（RPLIDAR / YDLIDAR 等）
 - 取付部材（M3スペーサー、ネジ、穴あきプレート、防振材、固定具）
 - 電源安定化（5V降圧/セルフパワーUSBハブ）
 - ケーブル固定（短い/L字USB、結束バンド、タイベース）
 - “水平・固定・安定給電”が最重要

[2] mapの出来の評価 / 良いテストコース
USER: このmapは良い？LiDARが良い地図を作れるか確認するコース/周回回数は？
ASSISTANT:
 - 地図は成立しているが、壁が太い/途切れ/未知領域が多い→安定度はまだ低め
 - テストコース条件: ループ閉じ + 角(90°) + 直線 + 狭所
 - 推奨コース例: 四角ループ+廊下往復 / 8の字
 - 周回回数: 最低3回、バラつくなら5回で再現性を見る

[3] 手持ちでコースを作るアイデア / マットに線は有効？
USER: 手持ちでコース作る案は？マットに線を書くだけでいい？壁は必要？
ASSISTANT:
 - LiDAR評価は床の線より“壁（面）”が必要
 - ダンボール/板/箱で簡易壁を作るのが最強
 - 箱2個だけでも8の字テストは可能だが、壁の近くでやると安定・判定が上がる

[4] 8の字コース図の明確化（配置の意図）
USER: もっと分かりやすく描いて。箱配置はどっち？
ASSISTANT:
 - 推奨: “箱を壁の近くに置き、箱の周りを回り込む”8の字
 - 理由: 壁（長い直線）+箱（局所特徴）を同時に見せてSLAM安定・ズレ判定が容易

[5] map品質は置いてPhase5へ進める？
USER: map性能は一旦置いてPhase5へ進める？
ASSISTANT:
 - OK。ただし最低ゲート必須:
   /scan, /imu/data, /odom が安定
   TF: odom->base_link と base_link->laser が成立
 - mapの“綺麗さ”よりTF/odomの土台が重要

[6] bringupで全センサー起動してるのにどこが悪い？
USER: bringupで全センサーをlaunchしている。どこが悪くてどこ直す？
ASSISTANT:
 - 主因候補: /scanが出ない or 不安定（デバイス/シリアル/モータ開始/topic名）
 - IMUは /imu ではなく /imu/data が正しい
 - Docker内で /dev/ttyLIDAR が見えているか、scan topic名が /scan か確認
 - rplidarで /start_motor が必要な環境がある→自動呼び出し対策を提案

[7] Phase5手順をコマンド化（起動前チェック含む）
USER: Phase5の手順を最初から最後までコマンドで。日本語で。
ASSISTANT:
 - bringup → preflight → EKF → /odometry/filtered確認 → TF確認 →（必要なら）SLAM/次段
 - “EKF常用”推奨（後段の基準を /odometry/filtered に揃える）

[8] EKFとは？ rplidar_ros と slam_toolbox の違いは？
USER: EKFって何？ rplidar_ros はLiDAR？slam_toolboxとの違いは？launchに入ってる？
ASSISTANT:
 - EKF=拡張カルマンフィルタ: imu/odom等を統合し安定推定（/odometry/filtered）を出す
 - rplidar_ros=LiDARドライバ（/scanをpublish）
 - slam_toolbox=/scanから地図(/map)と map->odom を推定するSLAM

[9] D) TFをEKFに一本化（ファイル&手順）
USER: TFをEKFに一本化するためのファイル/手順/確認順は？
ASSISTANT:
 - 方針: openloop_odom はTFを出さない、EKFがTFを出す（publish_tf切替）
 - 確認順: ノード存在→publish_tf確認→/odometry/filtered→tf2_echo→動かして更新確認

[10] /odometry/filtered が出ない原因
USER: なぜ /odometry/filtered が出ない？何を変えた？
ASSISTANT:
 - EKFノードが起動していない、または bringup_yaml に誤ったyamlを渡した等の起動ミス
 - 正しい起動と確認コマンドを提示

[11] Phase6へ行く前の最短テストと課題（距離スケール）
USER: Phase6前の最短テストとしてlogを見て。Phase6に行ける？
ASSISTANT:
 - Phase5（土台）はOK→Phase6へ進める
 - ただし openloop_odom は cmd_vel 積分なので距離スケールズレが出る
 - 低速2秒テストで距離増分を見て scale を合わせるのが推奨

[12] openloop_odom の linear_scale / angular_scale が反映されない
USER: param listでscaleが出ない（Node not found等）。どう直す？
ASSISTANT:
 - 実行中ノードが“古い版”の可能性→colcon build + source のズレ（overlay）を疑う
 - “実際にimportされているファイルパス”確認と、同一環境で再build/sourceを徹底
 - 最終的に param list に linear_scale / angular_scale が出れば成功

[13] 最終：Phase5完了宣言
USER: build後に scale が出た。Phase5完了？宣言して。
ASSISTANT:
 - linear_scale / angular_scale が param list に出た＝調整可能化が完了
 - センサー/TF/EKFの土台が揃ったため “Phase5 DONE” を宣言
```
