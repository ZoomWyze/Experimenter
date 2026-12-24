#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"
ENV_FILE="${PHYBENCH_ENV_FILE:-$ROOT_DIR/.env}"
# shellcheck source=../lib/load-env.sh
source "$ROOT_DIR/deploy/lib/load-env.sh"
phybench_load_env_defaults "$ENV_FILE"
CONTAINER="${PHYBENCH_CONTAINER:-phybench-isaac}"
VIEWER_CONTAINER="${PHYBENCH_VIEWER_CONTAINER:-phybench-web-viewer}"
docker stop "$CONTAINER" >/dev/null 2>&1 || true
docker stop "$VIEWER_CONTAINER" >/dev/null 2>&1 || true
echo "Stopped $CONTAINER and $VIEWER_CONTAINER."
