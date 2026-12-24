#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
source "$ROOT_DIR/deploy/lib/load-env.sh"
phybench_load_env_defaults "${PHYBENCH_ENV_FILE:-$ROOT_DIR/.env}"
source "$ROOT_DIR/deploy/lib/release-env.sh"

TASK_ID="${PHYBENCH_TASK:-${TASK:-refraction}}"
SEED="${PHYBENCH_SEED:-0}"
DIFFICULTY="${PHYBENCH_DIFFICULTY:-}"
IMAGE="${ISAACSIM_IMAGE:-nvcr.io/nvidia/isaac-sim:6.0.1}"
VIDEO_GPU="${ISAACSIM_VIDEO_GPU:-}"
VIDEO_FPS="${PHYBENCH_VIDEO_FPS:-10}"
CANDIDATE="${CANDIDATE:-}"
RUN_ID="${RUN_ID:-$(date +%Y%m%d-%H%M%S)-robot-free-${TASK_ID}-seed${SEED}}"
OUT_DIR="$ROOT_DIR/runs/$RUN_ID"
CANDIDATE_ARGS=()
CANDIDATE_LABEL="reference"

if [[ -n "$CANDIDATE" ]]; then
  if [[ ! -f "$CANDIDATE" ]]; then
    echo "Candidate does not exist: $CANDIDATE" >&2
    exit 2
  fi
  CANDIDATE="$(cd "$(dirname "$CANDIDATE")" && pwd)/$(basename "$CANDIDATE")"
  CANDIDATE_ARGS=(
    -e PHYBENCH_CANDIDATE=/workspace/candidate.py
    -v "$CANDIDATE:/workspace/candidate.py:ro"
  )
  CANDIDATE_LABEL="$CANDIDATE"
fi

mkdir -p "$OUT_DIR/frames"
printf 'task=%s\ntrack=robot-free-coding\nseed=%s\ndifficulty=%s\nimage=%s\ncandidate=%s\nrobot_present=0\ndirect_interventions=1\nrecord_video=%s\nvideo_gpu=%s\nvideo_fps=%s\n' \
  "$TASK_ID" "$SEED" "$DIFFICULTY" "$IMAGE" "$CANDIDATE_LABEL" "${RECORD_VIDEO:-0}" "$VIDEO_GPU" "$VIDEO_FPS" > "$OUT_DIR/config.env"

restore_output_ownership() {
  docker run --rm --user root -e NVIDIA_VISIBLE_DEVICES=void -v "$OUT_DIR:/outputs" --entrypoint /bin/sh "$IMAGE" \
    -c 'find /outputs -mindepth 1 -exec chown "$1:$2" {} +' _ "$(id -u)" "$(id -g)" \
    >/dev/null 2>&1 || true
}
trap restore_output_ownership EXIT

set +e
docker run --rm \
  --name "phybench-robot-free-${TASK_ID}-${RUN_ID}" \
  --user "$(id -u):$(id -g)" \
  --network none \
  --cap-drop=ALL \
  --group-add 1234 \
  --security-opt=no-new-privileges \
  -e NVIDIA_VISIBLE_DEVICES=void \
  -e PYTHONPATH=/workspace/phybench/src \
  -e PHYBENCH_ROBOT_FREE_TASK="$TASK_ID" \
  -e PHYBENCH_SEED="$SEED" \
  -e PHYBENCH_DIFFICULTY="$DIFFICULTY" \
  -e PHYBENCH_OUTPUT_DIR=/outputs \
  -e PHYBENCH_IMAGE_DIGEST="$(docker image inspect --format '{{.Id}}' "$IMAGE")" \
  "${CANDIDATE_ARGS[@]}" \
  "${PHYBENCH_RELEASE_ARGS[@]}" \
  -v "$ROOT_DIR/src:/workspace/phybench/src:ro" \
  -v "$ROOT_DIR/assets:/workspace/phybench/assets:ro" \
  -v "$OUT_DIR:/outputs" \
  --entrypoint /isaac-sim/python.sh \
  "$IMAGE" -m phybench.robot_free.runner \
  2>&1 | tee "$OUT_DIR/stdout.log"
RUN_STATUS="${PIPESTATUS[0]}"
set -e

if [[ "${RECORD_VIDEO:-0}" == "1" && "$RUN_STATUS" == "0" ]]; then
  source "$ROOT_DIR/deploy/lib/select-gpu.sh"
  VIDEO_GPU="$(phybench_select_gpu "$VIDEO_GPU")"
  printf 'selected_video_gpu_uuid=%s\n' "$VIDEO_GPU" >> "$OUT_DIR/config.env"
  mkdir -p "$OUT_DIR/video/overview"
  set +e
  docker run --rm \
    --name "phybench-robot-free-video-${TASK_ID}-${RUN_ID}" \
    --runtime=nvidia \
    --gpus "device=$VIDEO_GPU" \
    -e NVIDIA_VISIBLE_DEVICES="$VIDEO_GPU" \
    --ipc host \
    --shm-size=8g \
    --user root \
    -e OMNI_KIT_ALLOW_ROOT=1 \
    -e ACCEPT_EULA=Y \
    -e PRIVACY_CONSENT=Y \
    -e NVIDIA_DRIVER_CAPABILITIES=compute,utility,graphics \
    -e PHYBENCH_ROBOT_FREE_TASK="$TASK_ID" \
    -e PHYBENCH_OUTPUT_DIR=/outputs \
    -e PHYBENCH_EPISODE=/outputs/full_result.json \
    -e PHYBENCH_VIDEO_FRAMES=/outputs/video/overview \
    -e PHYBENCH_VIDEO_FPS="$VIDEO_FPS" \
    -e PHYBENCH_SCENE_PATH=/outputs/isaac-scene.usda \
    -e PYTHONPATH=/workspace/phybench/src \
    -v "$ROOT_DIR/src:/workspace/phybench/src:ro" \
    -v "$OUT_DIR:/outputs" \
    --entrypoint /isaac-sim/python.sh \
    "$IMAGE" /workspace/phybench/src/phybench/robot_free/isaac_video_runner.py \
    2>&1 | tee "$OUT_DIR/isaac-video.log"
  VIDEO_STATUS="${PIPESTATUS[0]}"
  set -e
  if [[ "$VIDEO_STATUS" != "0" || ! -s "$OUT_DIR/video_manifest.json" ]]; then
    if [[ "$VIDEO_STATUS" == "0" ]]; then
      VIDEO_STATUS=1
      echo "Isaac renderer exited without video_manifest.json" >&2
    fi
    RUN_STATUS="$VIDEO_STATUS"
  else
    PYTHONPATH="$ROOT_DIR/.runtime/media-python${PYTHONPATH:+:$PYTHONPATH}" \
      python3 "$ROOT_DIR/tools/media/video_mp4.py" \
      "$OUT_DIR/video/overview" "$OUT_DIR/isaac-overview.mp4" "$VIDEO_FPS"
  fi
fi

python3 "$ROOT_DIR/tools/dashboard/build_robot_free_dashboard.py" "$OUT_DIR"
echo "Robot-free run saved to $OUT_DIR"
exit "$RUN_STATUS"
