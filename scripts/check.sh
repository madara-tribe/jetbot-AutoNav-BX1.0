#!/usr/bin/env bash
set -euo pipefail

# JetBot bringup preflight checks (run INSIDE the same container where bringup runs)
# Usage:
#   bash preflight_checks.sh

RED='\033[0;31m'
GRN='\033[0;32m'
YLW='\033[0;33m'
NC='\033[0m'

say() { echo -e "${GRN}==>${NC} $*"; }
warn() { echo -e "${YLW}WARN:${NC} $*"; }
err() { echo -e "${RED}ERR:${NC} $*"; }

say "0) ROS2 environment"
command -v ros2 >/dev/null || { err "ros2 not found. Are you inside the correct container / did you source setup.bash?"; exit 1; }
ros2 -h >/dev/null || true

say "1) Device nodes (LiDAR / Camera)"
ls -l /dev/ttyLIDAR /dev/ttyUSB* 2>/dev/null || warn "No /dev/ttyLIDAR or /dev/ttyUSB* found"
ls -l /dev/video* 2>/dev/null || warn "No /dev/video* found"

say "2) Nodes (expect rplidar, openloop_odom, bno085, camera)"
ros2 node list || true

say "3) Topics (scan/imu/odom)"
ros2 topic list | grep -E "^(\/scan|\/odom|\/imu\/data|\/imu\/mag)$" || warn "Some expected topics missing (may be normal before bringup)"

say "4) LiDAR scan health"
if ros2 topic list | grep -q "^/scan$"; then
  # ros2 topic hz sometimes prints a WARNING even when data is flowing.
  ros2 topic hz /scan --window 20 || true
  say "  One sample from /scan:" 
  timeout 5 ros2 topic echo /scan --once || warn "No /scan sample within 5s"
else
  warn "/scan not listed yet"
fi

say "5) IMU health"
if ros2 topic list | grep -q "^/imu/data$"; then
  ros2 topic hz /imu/data --window 50 || true
  say "  One sample from /imu/data:" 
  timeout 5 ros2 topic echo /imu/data --once || warn "No /imu/data sample within 5s"
else
  warn "/imu/data not listed yet"
fi

say "6) Odom health"
if ros2 topic list | grep -q "^/odom$"; then
  ros2 topic hz /odom --window 50 || true
  say "  One sample from /odom:" 
  timeout 5 ros2 topic echo /odom --once || warn "No /odom sample within 5s"
else
  warn "/odom not listed yet"
fi

say "7) EKF health (/odometry/filtered + TF policy)"
if ros2 node list | grep -q "^/ekf_filter_node$"; then
  say "  ekf_filter_node: present"
  ros2 param get /ekf_filter_node publish_tf || true
else
  warn "ekf_filter_node is not running (Phase5 expects it if ekf.enable=true)"
fi

if ros2 topic list | grep -q "^/odometry/filtered$"; then
  ros2 topic hz /odometry/filtered --window 30 || true
  say "  One sample from /odometry/filtered:"
  timeout 5 ros2 topic echo /odometry/filtered --once || warn "No /odometry/filtered sample within 5s"
else
  warn "/odometry/filtered not listed yet"
fi

if ros2 node list | grep -q "^/openloop_odom_node$"; then
  ros2 param get /openloop_odom_node publish_tf || true
  ros2 param get /openloop_odom_node linear_scale || true
  ros2 param get /openloop_odom_node angular_scale || true
else
  warn "openloop_odom_node is not running"
fi

say "8) TF sanity (odom->base_link, base_link->laser)"
# These commands may block if TF missing; timeout keeps it from hanging.

check_tf() {
  local parent="$1" child="$2" label="$3"
  local out
  out=$(timeout 6 ros2 run tf2_ros tf2_echo "$parent" "$child" 2>/dev/null | head -n 20 || true)
  if echo "$out" | grep -qE "Translation:|Rotation:|At time"; then
    say "  TF $label OK"
  else
    warn "TF $label missing"
  fi
}

check_tf odom base_link "odom->base_link"
check_tf base_link laser "base_link->laser"

say "Done. If /scan /imu/data /odom /odometry/filtered and TF are OK, Phase5 is healthy."
