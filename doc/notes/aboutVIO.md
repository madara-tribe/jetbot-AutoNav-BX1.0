# ホイールエンコーダの弱点と VIO の調査メモ

odom の方式（エンコーダ・VIO など）を決めるときに集めた資料のリンクと要点です。Plan B VIO（cmd_vel の積分＋IMU の yaw 補正）を選んだ背景になっています。

元ファイル：`aboutVIO.txt`

```text
############# weakness of wheel encoder #############

🇯🇵 日本語サイト
⑥ Shogo Computing Laboratory — 弱点を2点に絞ってシンプルに解説
https://shogo82148.github.io/homepage/memo/tenchijin/odmetry.html
①誤差が累積し長距離走行では単体での高精度推定が困難、②タイヤの滑りを検出できない という2大弱点を日本語でわかりやすく説明。
⑦ 理系的な戯れ — マイクロマウスでの実測ベースで横滑り誤差を詳しく分析
https://rikei-tawamure.com/entry/2020/05/22/232227
エンコーダの離散サンプリングによる誤差と横滑りをシミュレーションで比較検証。数式ベースで深く理解したい場合に最適。
⑧ 横井戸.com（現場調整の重要性）— 実運用での問題を現場目線で解説
https://www.yokoido.com/post/odometric_accuracy
カタログ値のタイヤ径を使っても導入環境次第でうまくいかない場合や、機械誤差の影響 を実運用事例で解説。
⑨ 松尾研（東大）ルンバHack — ROS×LiDARとの組み合わせが前提になる理由
https://matsuolab.github.io/roomba_hack/course/chap4/localization/
センサの僅かの誤差の積み重ねで徐々にずれていくため、オドメトリ単体では不十分でLiDARスキャン情報との併用が必要 であることをROSの実装と合わせて解説。​​​​​​​​​​​​​​​​


英語サイト
① MathWorks（MATLAB）— エラー要因を実際にコードで可視化
https://www.mathworks.com/help/nav/ug/wheel-encoder-error-sources.html
ホイール半径誤差・スリップ・トラック幅バイアスなど各誤差をシミュレーションで確認できる。最も体系的。
② MIT CSAIL — オドメトリの限界を基礎から解説
https://groups.csail.mit.edu/drl/courses/cs54-2001s/odometry.html
誤差が累積し時間とともに増大すること、定期的に外部センサで補正が必要なこと を図付きで解説。
③ Robotics Stack Exchange — 実装者の生の声
https://answers.ros.org/question/241602/get-odometry-from-wheels-encoders/
シミュレーションでは計算が通っても実機ではスリップが無視できない という実践的な議論。IMUとの融合についても言及あり。
④ Robots Ops — 弱点を箇条書きでまとめたチュートリアル
https://www.robotsops.com/comprehensive-tutorial-on-wheel-encoders-in-robotops/
スリップによる誤差蓄積・光学式エンコーダへの埃や異物の影響・車輪データのみで他センサの補完が必要な点 など弱点が整理されている。
⑤ Clemson大学 論文（PDF）— 誤差の種類を網羅的に分類
https://open.clemson.edu/cgi/viewcontent.cgi?article=1248&context=all_theses
滑り床・急加速・急旋転でのスキッド、ホイール径のばらつき、ホイールベースの不確かさ など系統的/非系統的誤差を詳細に分類した学術論文。


############# エンコーダーを使わない代替手段#############
1. Visual Odometry（視覚的オドメトリ）
カメラ映像のフレーム間の特徴点の動きから自己移動量を推定する手法です。

使う技術： OpenCV（ORB/SIFT特徴点）、深度カメラ
JetBotとの相性： ◎ カメラが既にある
精度： エンコーダーより低いが実用レベルに到達可能
長期的価値： ★★★★★ → 後述

2. IMU（慣性計測ユニット）
加速度センサー＋ジャイロで速度・角度変化を積分して位置推定します。

使う技術： BNO085（既にポートフォリオで使用実績あり）
JetBotとの相性： ◎ I2C/SPI接続で簡単に追加可能
注意点： ドリフト（誤差の蓄積）が時間とともに増える

3. Visual Inertial Odometry（VIO）
カメラ＋IMUを融合して推定精度を高める手法。現在の自律移動ロボット研究の主流。

使う技術： VINS-Mono、ORB-SLAM3、OpenVINS
JetBotとの相性： ○ Jetsonの処理能力が必要
長期的価値： ★★★★★

4. LiDAR SLAM
LiDARの点群で地図を作りながら自己位置推定（SLAM）を行います。

使う技術： Cartographer、SLAM Toolbox（ROS2対応）
JetBotとの相性： △ LiDARを別途追加する必要あり
長期的価値： ★★★★☆


=> なぜVIOが最も価値が高いか
観点エンコーダーVIO屋外・段差での誤差大きい（スリップ）影響少ないセンサー追加コストエンコーダー代IMUのみ（安価）応用範囲車輪ロボットのみドローン・人型・車全般研究・実務での需要低下傾向急拡大中Autowareとの親和性△◎（NDT/IMU融合が標準）


############# about VIO  #############
実際に動かした系・実用レビュー系
① vins-application（GitHub）— Jetson + RealSense で実際に動かした結果をYouTubeつきでまとめたリポジトリ
https://github.com/engcang/vins-application
VINS-Mono・VINS-Fusion・OpenVINS・ORB-SLAM2などをJetson Xavier AGXやRealSense D435i・T265など複数センサで実際に動かした動画つきのまとめ。 GitHubハンドヘルドテストや地下トンネル1km走行など実用的なケースを収録。
② Run VIO on Jetson（arXiv論文PDF）— Jetson上での複数VIOアルゴリズムの性能比較
https://arxiv.org/abs/2103.01655
Jetson TX2・Xavier NX・AGX XavierでVINS-Mono・VINS-Fusion・Kimera・ORB-SLAM2などを動かし、精度・CPU使用率・メモリ消費を比較したベンチマーク論文。 arXivJetBotに近いスペックで何が動くか判断する際の参考に最適。
③ Intermodalics — RealSense D455 / T265 + Jetsonの実運用経験まとめ
https://www.intermodalics.ai/expertise/visual-inertial-odometry-vio
企業のVIO実装経験をもとに、ZED XやRealSenseのJetson連携について実務的な知見を解説している。

📘 実装チュートリアル・公式ドキュメント系
④ Nav2公式 — VIOをROS2のオドメトリとして組み込むチュートリアル
https://docs.nav2.org/tutorials/docs/integrating_vio.html
ZED XカメラとJetsonを組み合わせたVIO構成をROS2 Nav2に統合する手順を丁寧に解説。足がかりとして最も実用的なチュートリアル。 Nav2
⑤ NVIDIA Isaac ROS Visual SLAM（GitHub）— Jetson向けGPU加速VIO/VSLAM
https://github.com/NVIDIA-ISAAC-ROS/isaac_ros_visual_slam
ステレオカメラとIMUを使ったGPU加速SLAMパッケージ。ROS2対応でJetson上でリアルタイム動作が可能。 GitHubJetBotで使うなら最も相性が良い選択肢の一つ。
⑥ OpenVINS公式ドキュメント — ROS1/ROS2対応のインストールガイド
https://docs.openvins.com/gs-installing.html
研究用プラットフォームとして整備されており、ROS1・ROS2両対応でDockerイメージも提供、Ubuntu 16/18/20対応のビルド手順が詳しく記載されている。 Openvins
⑦ VINS-Mono（GitHub）— モノカメラ+IMUのVIOの定番実装
https://github.com/HKUST-Aerial-Robotics/VINS-Mono
HKUSTの研究グループによる最も広く使われているVIO実装。Docker対応でEuRoCデータセットですぐ試せる。
⑧ PX4公式 — RealSense T265を使ったVIOのROSとの接続手順
https://docs.px4.io/main/en/computer_vision/visual_inertial_odometry
Intel RealSense T265 + ROSでVIO情報をPX4に渡す具体的な配線・ソフト設定手順を解説。ドローン向けだがロボットにも応用可能。 PX4 Autopilot

💡 VIOの仕組みを理解するための読み物
⑨ Intel RealSense VIO解説 Whitepaper — VIOの概念をわかりやすく説明
https://dev.realsenseai.com/docs/intel-realsensetm-visual-slam-and-the-t265-tracking-camera
IMUは短時間（10ms単位）の速度・姿勢追跡が得意だが長時間ではドリフトし、カメラは逆に長期的な安定性がある。VIOはこの相補的な特性を融合することで精度を高める。 Realsenseaiという直感的な説明が秀逸。

まとめ：どこから始めるか
まず理解 → ⑨ Intel Whitepaper
コード動かす → ⑦ VINS-Mono（Docker）
Jetsonで本番 → ⑤ Isaac ROS Visual SLAM
ROS2 Nav2に統合 → ④ Nav2公式チュートリアル
複数手法を比較 → ② arXiv論文
```
