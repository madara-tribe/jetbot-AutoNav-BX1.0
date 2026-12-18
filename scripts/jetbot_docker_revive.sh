# 0) (推奨) L4Tを確認（タグ確認用）
head -n 1 /etc/nv_tegra_release

# 1) 公式JetBot v0.4.3 のイメージを pull（※L4Tが32.5.0想定）
sudo docker pull jetbot/jetbot:jupyter-0.4.3-32.5.0
sudo docker pull jetbot/jetbot:display-0.4.3-32.5.0

# 2) 既存コンテナを消して作り直す（= “元のDocker環境を復活”）
sudo docker rm -f jetbot_jupyter jetbot_display >/dev/null 2>&1 || true

# 3) Jupyterコンテナ起動
sudo docker run -d --restart unless-stopped \
  --name jetbot_jupyter \
  --network host --privileged --runtime nvidia \
  -v $HOME:/workspace --workdir /workspace \
  jetbot/jetbot:jupyter-0.4.3-32.5.0

# 4) OLED(display)コンテナ起動（I2Cを渡す）
sudo docker run -d --restart unless-stopped \
  --name jetbot_display \
  --network host --privileged --runtime nvidia \
  --device /dev/i2c-1 \
  -v $HOME:/workspace --workdir /workspace \
  jetbot/jetbot:display-0.4.3-32.5.0

# 5) 確認
sudo docker ps

# 6) OLEDを復活させたいとき（rebootの前にこれ）
sudo docker restart jetbot_display
sudo i2cdetect -y -r 1

