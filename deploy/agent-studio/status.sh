#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"
source "$ROOT_DIR/deploy/lib/load-env.sh"
phybench_load_env_defaults "${PHYBENCH_ENV_FILE:-$ROOT_DIR/.env}"
source "$ROOT_DIR/.secrets/studio.env"
PORT="${PHYBENCH_STUDIO_PORT:-8098}"
docker inspect "${PHYBENCH_STUDIO_CONTAINER:-phybench-agent-studio}" --format \
  'web={{.State.Status}} restart={{.HostConfig.RestartPolicy.Name}}'
docker inspect "${PHYBENCH_STUDIO_VIEWER_CONTAINER:-phybench-agent-studio-viewer}" --format \
  'viewer={{.State.Status}} restart={{.HostConfig.RestartPolicy.Name}}'
curl -fsS -H "Authorization: Bearer $PHYBENCH_STUDIO_ACCESS_TOKEN" \
  "http://127.0.0.1:${PORT}/api/health"
