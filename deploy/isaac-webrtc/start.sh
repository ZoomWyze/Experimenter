#!/usr/bin/env bash
set -euo pipefail

# Isaac Sim WebRTC service that renders AI4S-Experimenter scenes for Agent Studio.
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"
ENV_FILE="${PHYBENCH_ENV_FILE:-$ROOT_DIR/.env}"
# shellcheck source=../lib/load-env.sh
source "$ROOT_DIR/deploy/lib/load-env.sh"
phybench_load_env_defaults "$ENV_FILE"

IMAGE="${ISAACSIM_IMAGE:-nvcr.io/nvidia/isaac-sim:6.0.1}"
CONTAINER="${PHYBENCH_CONTAINER:-phybench-isaac}"
VIEWER_IMAGE="${PHYBENCH_VIEWER_IMAGE:-phybench-web-viewer:1.14.2}"
VIEWER_CONTAINER="${PHYBENCH_VIEWER_CONTAINER:-phybench-web-viewer}"
STREAM_HOST="${ISAACSIM_HOST:-127.0.0.1}"
SIGNAL_PORT="${ISAACSIM_SIGNAL_PORT:-49101}"
STREAM_PORT="${ISAACSIM_STREAM_PORT:-47999}"
ACTIVE_GPU=0
STREAM_WIDTH="${ISAACSIM_STREAM_WIDTH:-1920}"
STREAM_HEIGHT="${ISAACSIM_STREAM_HEIGHT:-1080}"
STREAM_RUNTIME="${PHYBENCH_STREAM_RUNTIME:-/workspace/phybench/src/phybench/studio/isaac_runtime.py}"
VIEWER_PORT="${ISAACSIM_VIEWER_PORT:-8212}"
VIEWER_BIND_IP="${ISAACSIM_VIEWER_BIND_IP:-127.0.0.1}"
ENABLE_VIEWER="${ISAACSIM_ENABLE_VIEWER:-0}"

if [[ "$ENABLE_VIEWER" == "1" ]] && ! docker image inspect "$VIEWER_IMAGE" >/dev/null 2>&1; then
    echo "Missing $VIEWER_IMAGE; build it from $ROOT_DIR/deploy/web-viewer/Dockerfile first." >&2
    exit 1
fi

for required in "$ROOT_DIR/assets" "$ROOT_DIR/src" "$ROOT_DIR/deploy"; do
  if [[ ! -d "$required" ]]; then
    echo "Missing required repository directory: $required" >&2
    exit 1
  fi
done

source "$ROOT_DIR/deploy/lib/select-gpu.sh"
VISIBLE_GPUS="$(phybench_select_gpu "${ISAACSIM_VISIBLE_GPUS:-}")"
GPU_ARGS=(--gpus "device=$VISIBLE_GPUS")
for cap in /dev/nvidia-caps/nvidia-cap1 /dev/nvidia-caps/nvidia-cap2; do
    if [[ -e "$cap" ]]; then
        GPU_ARGS+=(--device="$cap")
    fi
done

docker rm -f "$CONTAINER" >/dev/null 2>&1 || true
docker rm -f "$VIEWER_CONTAINER" >/dev/null 2>&1 || true

docker run -d \
  --name "$CONTAINER" \
  --label "com.phybench.owner=${PHYBENCH_OWNER:-${USER:-phybench}}" \
  --label "com.phybench.service=isaac-sim-webrtc" \
  --restart unless-stopped \
  --runtime=nvidia \
  "${GPU_ARGS[@]}" \
  --network host \
  --ipc host \
  --shm-size=8g \
  --user root \
  --health-cmd "/workspace/phybench/deploy/isaac-webrtc/healthcheck.sh" \
  --health-interval=30s \
  --health-timeout=10s \
  --health-start-period=360s \
  --health-retries=5 \
  --tmpfs /isaac-sim/.cache:rw,exec,size=8g,mode=1777 \
  --tmpfs /isaac-sim/.nv/ComputeCache:rw,exec,size=2g,mode=1777 \
  --tmpfs /root/.nvidia-omniverse/logs:rw,exec,size=2g,mode=1777 \
  --tmpfs /root/.nvidia-omniverse/config:rw,exec,size=512m,mode=1777 \
  --tmpfs /root/.local/share/ov/data:rw,exec,size=4g,mode=1777 \
  --tmpfs /root/.local/share/ov/pkg:rw,exec,size=4g,mode=1777 \
  -e OMNI_KIT_ALLOW_ROOT=1 \
  -e ACCEPT_EULA=Y \
  -e PRIVACY_CONSENT=Y \
  -e NVIDIA_DRIVER_CAPABILITIES=compute,utility,graphics,video,display \
  -e NVIDIA_VISIBLE_DEVICES="$VISIBLE_GPUS" \
  -e PYTHONPATH=/workspace/phybench/src \
  -e ISAACSIM_HOST="$STREAM_HOST" \
  -e ISAACSIM_SIGNAL_PORT="$SIGNAL_PORT" \
  -e ISAACSIM_STREAM_PORT="$STREAM_PORT" \
  -e PHYBENCH_STUDIO_CAPTURE_ROOT=/workspace/phybench/runs/studio \
  -e PHYBENCH_STUDIO_CONTROL_PORT="${PHYBENCH_STUDIO_CONTROL_PORT:-49120}" \
  -e PHYBENCH_STUDIO_CAPTURE_WRITE_TIMEOUT_S="${PHYBENCH_STUDIO_CAPTURE_WRITE_TIMEOUT_S:-15}" \
  -e PHYBENCH_STUDIO_CONTROL_CAPTURE_TIMEOUT_S="${PHYBENCH_STUDIO_CONTROL_CAPTURE_TIMEOUT_S:-300}" \
  -e PHYBENCH_STUDIO_DEFAULT_TASK="${PHYBENCH_STUDIO_DEFAULT_TASK:-}" \
  -e PHYBENCH_ENABLED_TASKS="${PHYBENCH_ENABLED_TASKS:-}" \
  -v "$ROOT_DIR/assets:/workspace/phybench/assets:ro" \
  -v "$ROOT_DIR/src:/workspace/phybench/src:ro" \
  -v "$ROOT_DIR/deploy:/workspace/phybench/deploy:ro" \
  -v "$ROOT_DIR/runs:/workspace/phybench/runs" \
  "$IMAGE" \
  --/renderer/multiGpu/enabled=false \
  --/renderer/activeGpu="$ACTIVE_GPU" \
  --/app/window/width="$STREAM_WIDTH" \
  --/app/window/height="$STREAM_HEIGHT" \
  --/app/window/hideUi=true \
  --/persistent/app/viewport/noPadding=true \
  --/exts/omni.kit.livestream.app/primaryStream/publicIp="$STREAM_HOST" \
  --/exts/omni.kit.livestream.app/primaryStream/signalPort="$SIGNAL_PORT" \
  --/exts/omni.kit.livestream.app/primaryStream/streamPort="$STREAM_PORT" \
  --/exts/omni.kit.livestream.app/primaryStream/allowDynamicResize=true \
  --/exts/omni.kit.livestream.app/primaryStream/targetFps=30 \
  --exec "$STREAM_RUNTIME"

if [[ "$ENABLE_VIEWER" == "1" ]]; then
  # Optional CPU-only browser fallback. The native Mac Isaac WebRTC client
  # does not need this container.
  docker run -d \
    --name "$VIEWER_CONTAINER" \
    --label "com.phybench.owner=${PHYBENCH_OWNER:-${USER:-phybench}}" \
    --label "com.phybench.service=isaac-web-viewer" \
    --restart unless-stopped \
    -e NVIDIA_VISIBLE_DEVICES=void \
    -p "$VIEWER_BIND_IP:$VIEWER_PORT:8210" \
    "$VIEWER_IMAGE"
fi

echo "Started $CONTAINER for this account on $STREAM_HOST (TCP $SIGNAL_PORT, UDP $STREAM_PORT)."
if [[ "$ENABLE_VIEWER" == "1" ]]; then
  echo "Started optional $VIEWER_CONTAINER at http://$VIEWER_BIND_IP:$VIEWER_PORT/ ."
fi
