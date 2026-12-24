#!/usr/bin/env bash
set -euo pipefail
docker stop "${PHYBENCH_STUDIO_CONTAINER:-phybench-agent-studio}" \
  "${PHYBENCH_STUDIO_VIEWER_CONTAINER:-phybench-agent-studio-viewer}" >/dev/null 2>&1 || true
echo "Stopped AI4S-Experimenter Agent Studio web and viewer containers."
