#!/usr/bin/env bash
set -euo pipefail

# ============================================================
# JetBot Dev Container Runner (minimal, stable)
# Usage:
#   BRIO_DEV=/dev/video/usb_cam ./run.sh
#
# What it does:
# - Mount: /home/jetbot/place -> /workspace/ros2_ws (fixed)
# - Pass devices: Camera -> /dev/video0, LiDAR -> /dev/ttyLIDAR (+ /dev/ttyUSB0 symlink), I2C -> /dev/i2c-1
# - Auto-mount camera calibration yaml to:
#     /root/.ros/camera_info/uvc_camera.yaml
#   from host default:
#     /home/jetbot/place/selfdrive_base/Docker/camera_info/uvc_camera.yaml
# ============================================================

NAME="${NAME:-jetbot_ros2}"
IMG="${IMG:-ros2-humble-jetbot-dev}"

# Fixed mount (user requirement)
HOST_WS="/home/jetbot/place"
CONT_WS="/workspace/ros2_ws"

# Devices (overrideable, but you usually only set BRIO_DEV)
BRIO_DEV="${BRIO_DEV:-/dev/video/usb_cam}"   # e.g. /dev/video/usb_cam or /dev/video0
LIDAR_DEV="${LIDAR_DEV:-/dev/ttyLIDAR}"      # host-side stable name (udev). fallback auto-detect below.

# ROS2 env
ROS_DOMAIN_ID="${ROS_DOMAIN_ID:-0}"
FASTDDS_BUILTIN_TRANSPORTS="${FASTDDS_BUILTIN_TRANSPORTS:-UDPv4}"

# Calibration yaml (DEFAULT path requested by user)
DEFAULT_CAL_YAML="${HOST_WS}/selfdrive_base/Docker/camera_info/uvc_camera.yaml"
# Optional override (rarely needed)
CAMERA_INFO_YAML="${CAMERA_INFO_YAML:-}"

log(){ echo "[INFO] $*"; }
warn(){ echo "[WARN] $*" >&2; }
die(){ echo "[ERROR] $*" >&2; exit 1; }

# ---- mount sanity ----
[[ -d "${HOST_WS}" ]] || die "Host mount path not found: ${HOST_WS}"

# ---- camera device ----
[[ -e "${BRIO_DEV}" ]] || die "Camera device not found: ${BRIO_DEV}"
CAM_REAL="$(readlink -f "${BRIO_DEV}")"
log "Camera: ${BRIO_DEV} -> ${CAM_REAL}"

# ---- lidar device (best-effort) ----
LIDAR_REAL=""
if [[ -e "${LIDAR_DEV}" ]]; then
  LIDAR_REAL="$(readlink -f "${LIDAR_DEV}")"
else
  # fallback: CP2102 by-id then ttyUSB0
  BYID="$(ls -1 /dev/serial/by-id/*CP2102* 2>/dev/null | head -n1 || true)"
  if [[ -n "${BYID}" ]]; then
    LIDAR_REAL="$(readlink -f "${BYID}")"
    log "LiDAR: ${BYID} -> ${LIDAR_REAL}"
  elif [[ -e /dev/ttyUSB0 ]]; then
    LIDAR_REAL="/dev/ttyUSB0"
    log "LiDAR: /dev/ttyUSB0"
  else
    warn "LiDAR not detected (no ${LIDAR_DEV}, no by-id CP2102, no /dev/ttyUSB0)."
  fi
fi

# ---- camera calibration mount (auto) ----
CAL_MOUNT_ARGS=()
if [[ -n "${CAMERA_INFO_YAML}" ]]; then
  [[ -e "${CAMERA_INFO_YAML}" ]] || die "CAMERA_INFO_YAML not found: ${CAMERA_INFO_YAML}"
  CAL_MOUNT_ARGS+=( -v "${CAMERA_INFO_YAML}:/root/.ros/camera_info/uvc_camera.yaml:ro" )
  log "Camera calibration mounted from CAMERA_INFO_YAML=${CAMERA_INFO_YAML}"
else
  if [[ -e "${DEFAULT_CAL_YAML}" ]]; then
    CAL_MOUNT_ARGS+=( -v "${DEFAULT_CAL_YAML}:/root/.ros/camera_info/uvc_camera.yaml:ro" )
    log "Camera calibration mounted from default: ${DEFAULT_CAL_YAML}"
  else
    warn "Camera calibration yaml not found at default path:"
    warn "  ${DEFAULT_CAL_YAML}"
    warn "v4l2_camera will run but /root/.ros/camera_info/uvc_camera.yaml will be missing."
  fi
fi

# ---- recreate container (clean) ----
docker rm -f "${NAME}" >/dev/null 2>&1 || true

# ---- docker args ----
ARGS=(
  -d --name "${NAME}"
  --net=host --ipc=host --pid=host
  --privileged
  --group-add video --group-add dialout
  -e "ROS_DOMAIN_ID=${ROS_DOMAIN_ID}"
  -e "FASTDDS_BUILTIN_TRANSPORTS=${FASTDDS_BUILTIN_TRANSPORTS}"
  -v "${HOST_WS}:${CONT_WS}"
  --device "${CAM_REAL}:/dev/video0"
)

# LiDAR: expose as /dev/ttyLIDAR inside container (stable)
if [[ -n "${LIDAR_REAL}" ]]; then
  ARGS+=( --device "${LIDAR_REAL}:/dev/ttyLIDAR" )
fi

# I2C (optional)
if [[ -e /dev/i2c-1 ]]; then
  ARGS+=( --device /dev/i2c-1 )
else
  warn "/dev/i2c-1 not found on host. IMU may not work."
fi

# Calibration mount
ARGS+=( "${CAL_MOUNT_ARGS[@]}" )

log "Starting container: ${NAME} (image=${IMG})"
docker run "${ARGS[@]}" "${IMG}" sleep infinity

# ---- inside-container aliases (camera + lidar) ----
docker exec "${NAME}" bash -lc '
  set -e
  ln -sf /dev/video0 /dev/video-cam

  # Compatibility: some drivers use /dev/ttyUSB0
  if [ -e /dev/ttyLIDAR ]; then
    ln -sf /dev/ttyLIDAR /dev/ttyUSB0
  elif [ -e /dev/ttyUSB0 ]; then
    ln -sf /dev/ttyUSB0 /dev/ttyLIDAR
  fi

  mkdir -p /root/.ros/camera_info
  echo "[INFO] Devices in container:"
  ls -l /dev/video0 /dev/video-cam || true
  ls -l /dev/ttyLIDAR /dev/ttyUSB0 2>/dev/null || true
  echo "[INFO] Camera calibration:"
  ls -l /root/.ros/camera_info/uvc_camera.yaml 2>/dev/null || true
'

# ============================================================
# [ADDED] Launch JupyterLab in background (like r1.sh)
#  - DOES NOT change container command (still sleep infinity)
#  - Just starts jupyter via docker exec -d and prints URL
# ============================================================

JETBOT_IP="${JETBOT_IP:-<JETBOT_IP>}"
JUPYTER_PORT="${JUPYTER_PORT:-8888}"
NOTEBOOK_DIR_IN_CONTAINER="${NOTEBOOK_DIR_IN_CONTAINER:-${CONT_WS}/notebooks}"

docker exec -d "${NAME}" bash -lc "
  set -e
  mkdir -p '${NOTEBOOK_DIR_IN_CONTAINER}'
  source /opt/ros/humble/setup.bash || true
  if [ -f '${CONT_WS}/ros_ws/install/setup.bash' ]; then
    source '${CONT_WS}/ros_ws/install/setup.bash'
  fi

  # Install Jupyter only if missing
  if ! command -v jupyter >/dev/null 2>&1; then
    python3 -m pip install --no-cache-dir jupyterlab ipywidgets
  fi

  # Start Jupyter in background
  nohup python3 -m jupyter lab \
    --ip=0.0.0.0 --port='${JUPYTER_PORT}' \
    --allow-root \
    --notebook-dir='${NOTEBOOK_DIR_IN_CONTAINER}' \
    --ServerApp.token='' \
    > /tmp/jupyter.log 2>&1 &
"

log "Jupyter: http://${JETBOT_IP}:${JUPYTER_PORT}/lab"
log "Jupyter log (in container): tail -n 50 /tmp/jupyter.log"

# ---- keep original behavior: auto enter container ----
log "Enter: docker exec -it ${NAME} bash"
docker exec -it "${NAME}" bash

