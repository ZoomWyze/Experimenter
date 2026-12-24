#!/usr/bin/env bash
set -euo pipefail

log_dir=/root/.nvidia-omniverse/logs/Kit
latest="$(find "$log_dir" -type f -name 'kit_*.log' -printf '%T@ %p\n' 2>/dev/null | sort -nr | head -1 | cut -d' ' -f2-)"
[[ -n "$latest" ]]
grep -q 'Isaac Sim Full Streaming App is loaded' "$latest"
grep -Eq '\[phybench-studio\] READY' "$latest"
