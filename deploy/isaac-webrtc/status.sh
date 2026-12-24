#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"
ENV_FILE="${PHYBENCH_ENV_FILE:-$ROOT_DIR/.env}"
# shellcheck source=../lib/load-env.sh
source "$ROOT_DIR/deploy/lib/load-env.sh"
phybench_load_env_defaults "$ENV_FILE"

CONTAINER="${PHYBENCH_CONTAINER:-phybench-isaac}"
SIGNAL_PORT="${ISAACSIM_SIGNAL_PORT:-49101}"
STREAM_PORT="${ISAACSIM_STREAM_PORT:-47999}"

docker inspect "$CONTAINER" --format \
  'name={{.Name}} state={{.State.Status}} health={{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}} image={{.Config.Image}}'
docker inspect "$CONTAINER" --format \
  '{{range .Mounts}}{{println .Source "->" .Destination "mode=" .Mode}}{{end}}'
ss -lnt | grep -E ":${SIGNAL_PORT}\\b" || true
echo "Expected WebRTC endpoint: TCP ${SIGNAL_PORT}, UDP ${STREAM_PORT}"
docker logs --tail 300 "$CONTAINER" 2>&1 | \
  grep -E 'Isaac Sim Full Streaming App is loaded|app ready|phybench-studio|NVST_R_GENERIC_ERROR|Failed to create video stream' | \
  tail -40 || true
