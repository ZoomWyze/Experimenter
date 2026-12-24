#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"
source "$ROOT_DIR/deploy/lib/load-env.sh"
phybench_load_env_defaults "${PHYBENCH_ENV_FILE:-$ROOT_DIR/.env}"
source "$ROOT_DIR/deploy/lib/release-env.sh"

STUDIO_CONTAINER="${PHYBENCH_STUDIO_CONTAINER:-phybench-agent-studio}"
VIEWER_CONTAINER="${PHYBENCH_STUDIO_VIEWER_CONTAINER:-phybench-agent-studio-viewer}"
VIEWER_IMAGE="${PHYBENCH_STUDIO_VIEWER_IMAGE:-phybench-agent-studio-viewer:1.14.2}"
BASE_VIEWER_IMAGE="${PHYBENCH_BASE_VIEWER_IMAGE:-phybench-web-viewer:1.14.2}"
STUDIO_PORT="${PHYBENCH_STUDIO_PORT:-8098}"
VIEWER_PORT="${PHYBENCH_STUDIO_VIEWER_PORT:-8213}"
CONTROL_PORT="${PHYBENCH_STUDIO_CONTROL_PORT:-49120}"
PUBLIC_HOST="${ISAACSIM_HOST:-127.0.0.1}"
SIGNAL_PORT="${ISAACSIM_SIGNAL_PORT:-49101}"
STREAM_PORT="${ISAACSIM_STREAM_PORT:-47999}"
IMAGE="${ISAACSIM_IMAGE:-nvcr.io/nvidia/isaac-sim:6.0.1}"
STUDIO_ENV="$ROOT_DIR/.secrets/studio.env"
OPENAI_ENV="$ROOT_DIR/.secrets/openai.env"
ANTHROPIC_ENV="$ROOT_DIR/.secrets/anthropic.env"
PROVIDER_ARGS=()
OPENAI_OVERRIDE_ARGS=()
LOCAL_RELAY_URL="https://127.0.0.1:18443/openai/v1"

if [[ -n "${PHYBENCH_OPENAI_BASE_URL:-}" ]]; then
  OPENAI_OVERRIDE_ARGS=(-e "PHYBENCH_OPENAI_BASE_URL=$PHYBENCH_OPENAI_BASE_URL")
elif curl -kfsS --max-time 5 "$LOCAL_RELAY_URL" >/dev/null 2>&1; then
  OPENAI_OVERRIDE_ARGS=(-e "PHYBENCH_OPENAI_BASE_URL=$LOCAL_RELAY_URL")
fi

if [[ -s "$OPENAI_ENV" ]]; then
  PROVIDER_ARGS+=(-e PHYBENCH_OPENAI_CONFIG=/secrets/openai.env -v "$OPENAI_ENV:/secrets/openai.env:ro")
fi
if [[ -s "$ANTHROPIC_ENV" ]]; then
  PROVIDER_ARGS+=(-e PHYBENCH_ANTHROPIC_CONFIG=/secrets/anthropic.env -v "$ANTHROPIC_ENV:/secrets/anthropic.env:ro")
fi
if [[ ${#PROVIDER_ARGS[@]} -eq 0 ]]; then
  echo "Configure at least one model provider: $OPENAI_ENV or $ANTHROPIC_ENV" >&2
  exit 2
fi
for passthrough in PHYBENCH_STUDIO_MODELS PHYBENCH_STUDIO_ANTHROPIC_MODELS PHYBENCH_STUDIO_DEFAULT_MODEL PHYBENCH_STUDIO_CONTROL_CAPTURE_TIMEOUT_S PHYBENCH_STUDIO_MAX_TOOL_ROUNDS; do
  if [[ -n "${!passthrough:-}" ]]; then
    PROVIDER_ARGS+=(-e "$passthrough=${!passthrough}")
  fi
done
if [[ ! -s "$STUDIO_ENV" ]]; then
  umask 077
  mkdir -p "$ROOT_DIR/.secrets"
  printf 'PHYBENCH_STUDIO_ACCESS_TOKEN=%s\n' "$(openssl rand -hex 32)" > "$STUDIO_ENV"
fi
phybench_load_env_defaults "$STUDIO_ENV"
: "${PHYBENCH_STUDIO_ACCESS_TOKEN:?missing studio access token}"
export PHYBENCH_ENABLED_TASKS="${PHYBENCH_ENABLED_TASKS:-}"

# Audit the effective task plugins and model-visible tool surface before any
# Isaac/GPU workload starts. This container has no GPU device request.
PRIVILEGED_ENV_ARGS=()
while IFS= read -r variable; do
  [[ -z "$variable" ]] && continue
  PRIVILEGED_ENV_ARGS+=(-e "$variable")
done < <(compgen -e | grep -Ei '^PHYBENCH_.*(ORACLE|TRUTH|DEBUG)' || true)
docker run --rm --network none \
  --env-file "$STUDIO_ENV" \
  -e NVIDIA_VISIBLE_DEVICES=void \
  -e PYTHONPATH=/workspace/phybench/src:/workspace/phybench \
  -v "$ROOT_DIR/src:/workspace/phybench/src:ro" \
  -v "$ROOT_DIR/tools:/workspace/phybench/tools:ro" \
  -v "$ROOT_DIR/assets:/workspace/phybench/assets:ro" \
  -v "$ROOT_DIR/docs:/workspace/phybench/docs:ro" \
  --entrypoint /isaac-sim/python.sh \
  -e "PHYBENCH_ENABLED_TASKS=$PHYBENCH_ENABLED_TASKS" \
  "${PRIVILEGED_ENV_ARGS[@]}" \
  "$IMAGE" -m tools.repository.check_capabilities >/dev/null

if ! docker image inspect "$BASE_VIEWER_IMAGE" >/dev/null 2>&1; then
  echo "Missing $BASE_VIEWER_IMAGE; build it first: docker build -t $BASE_VIEWER_IMAGE $ROOT_DIR/deploy/web-viewer" >&2
  exit 1
fi
if [[ "$PUBLIC_HOST" == 127.* || "$PUBLIC_HOST" == localhost ]]; then
  echo "Warning: ISAACSIM_HOST=$PUBLIC_HOST; a browser on another machine will get no video. Set it to an address that browser can reach." >&2
fi

docker build \
  -f "$SCRIPT_DIR/viewer.Dockerfile" \
  --build-arg BASE_VIEWER_IMAGE="$BASE_VIEWER_IMAGE" \
  --build-arg ISAACSIM_HOST="$PUBLIC_HOST" \
  --build-arg ISAACSIM_SIGNAL_PORT="$SIGNAL_PORT" \
  --build-arg ISAACSIM_STREAM_PORT="$STREAM_PORT" \
  -t "$VIEWER_IMAGE" \
  "$ROOT_DIR"

PHYBENCH_STREAM_RUNTIME=/workspace/phybench/src/phybench/studio/isaac_runtime.py \
  "$ROOT_DIR/deploy/isaac-webrtc/start.sh"

for _ in $(seq 1 180); do
  if curl -fsS --max-time 2 "http://127.0.0.1:${CONTROL_PORT}/health" | grep -q '"ready": true'; then
    break
  fi
  sleep 2
done
curl -fsS --max-time 3 "http://127.0.0.1:${CONTROL_PORT}/health" | grep -q '"ready": true'

docker rm -f "$VIEWER_CONTAINER" "$STUDIO_CONTAINER" >/dev/null 2>&1 || true
docker run -d \
  --name "$VIEWER_CONTAINER" \
  --label "com.phybench.owner=${PHYBENCH_OWNER:-${USER:-phybench}}" \
  --label com.phybench.service=agent-studio-viewer \
  --restart unless-stopped \
  -e NVIDIA_VISIBLE_DEVICES=void \
  -p "127.0.0.1:${VIEWER_PORT}:8210" \
  "$VIEWER_IMAGE" >/dev/null

docker run -d \
  --name "$STUDIO_CONTAINER" \
  --label "com.phybench.owner=${PHYBENCH_OWNER:-${USER:-phybench}}" \
  --label com.phybench.service=agent-studio \
  --restart unless-stopped \
  --no-healthcheck \
  -e NVIDIA_VISIBLE_DEVICES=void \
  --network host \
  --user "$(id -u):$(id -g)" \
  --group-add 1234 \
  --env-file "$STUDIO_ENV" \
  -e "PHYBENCH_STUDIO_ACCESS_TOKEN=$PHYBENCH_STUDIO_ACCESS_TOKEN" \
  -e "PHYBENCH_ENABLED_TASKS=$PHYBENCH_ENABLED_TASKS" \
  "${PRIVILEGED_ENV_ARGS[@]}" \
  "${OPENAI_OVERRIDE_ARGS[@]}" \
  "${PROVIDER_ARGS[@]}" \
  "${PHYBENCH_RELEASE_ARGS[@]}" \
  -e HOME=/tmp/phybench-studio-home \
  -e PYTHONPATH=/workspace/phybench/src \
  -e PHYBENCH_STUDIO_HOST=127.0.0.1 \
  -e PHYBENCH_STUDIO_PORT="$STUDIO_PORT" \
  -e PHYBENCH_STUDIO_RUN_ROOT=/workspace/phybench/runs/studio \
  -e PHYBENCH_IMAGE_DIGEST="$(docker image inspect --format '{{.Id}}' "$IMAGE")" \
  -e PHYBENCH_ISAAC_CONTROL_URL="http://127.0.0.1:${CONTROL_PORT}/command" \
  -e PHYBENCH_ISAAC_HEALTH_URL="http://127.0.0.1:${CONTROL_PORT}/health" \
  -e PHYBENCH_VIEWER_ORIGIN="http://127.0.0.1:${VIEWER_PORT}" \
  -v "$ROOT_DIR/src:/workspace/phybench/src:ro" \
  -v "$ROOT_DIR/assets:/workspace/phybench/assets:ro" \
  -v "$ROOT_DIR/runs:/workspace/phybench/runs" \
  --entrypoint /isaac-sim/python.sh \
  "$IMAGE" -m phybench.studio.server >/dev/null

for _ in $(seq 1 45); do
  if curl -fsS --max-time 2 \
      -H "Authorization: Bearer $PHYBENCH_STUDIO_ACCESS_TOKEN" \
      "http://127.0.0.1:${STUDIO_PORT}/api/health" >/dev/null; then
    break
  fi
  sleep 1
done
curl -fsS --max-time 3 \
  -H "Authorization: Bearer $PHYBENCH_STUDIO_ACCESS_TOKEN" \
  "http://127.0.0.1:${STUDIO_PORT}/api/health" >/dev/null

echo "AI4S-Experimenter Agent Studio is ready:"
echo "Create an SSH forward on your workstation:"
echo "ssh -N -L 18098:127.0.0.1:${STUDIO_PORT} <server>"
echo "Then open: http://127.0.0.1:18098/?token=${PHYBENCH_STUDIO_ACCESS_TOKEN}"
