#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
PYTHON="${PHYBENCH_LOCAL_PYTHON:-$HOME/.local/share/ai4s-experimenter/venv/bin/python}"
# Keep existing installations usable; an explicit override never falls back.
if [[ -z "${PHYBENCH_LOCAL_PYTHON:-}" && ! -x "$PYTHON" && -x "$HOME/.local/share/benchtop/venv/bin/python" ]]; then
  PYTHON="$HOME/.local/share/benchtop/venv/bin/python"
fi
if [[ ! -x "$PYTHON" ]]; then
  echo "Local Python environment missing: $PYTHON. See docs/numerical-isolation.md." >&2
  exit 2
fi
exec "$PYTHON" "$ROOT_DIR/tools/evaluation/run_numerical_local.py" "$@"
