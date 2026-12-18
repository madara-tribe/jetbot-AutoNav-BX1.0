# Minimal Makefile (single entry command)
# Usage:
#   make in
# or
#   BRIO_DEV=/dev/video/usb_cam ./run.sh
.PHONY: build in exec rm

run1:
	docker build -f Dockerfile.ros2-humble-base -t ros2-humble-base .
run2:
	docker build -f Dockerfile.ros2-humble-jetbot-dev -t ros2-humble-jetbot-dev .
in:
	BRIO_DEV=/dev/video/usb_cam ./run.sh

exec:
	docker exec -it jetbot_ros2 bash

rm:
	docker rm -f jetbot_ros2
