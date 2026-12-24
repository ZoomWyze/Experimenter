#!/usr/bin/env bash
# Bind the external manifest without adding generated files to the source snapshot.
PHYBENCH_RELEASE_ARGS=()
release_manifest="${PHYBENCH_RELEASE_MANIFEST:-}"
if [[ -z "$release_manifest" && "$(basename "$ROOT_DIR")" == source && -f "$ROOT_DIR/../manifest.json" ]]; then
  release_manifest="$ROOT_DIR/../manifest.json"
fi
if [[ -n "$release_manifest" ]]; then
  [[ -f "$release_manifest" ]] || { echo "Release manifest not found" >&2; exit 2; }
  PHYBENCH_RELEASE_ARGS=(-v "$release_manifest:/release/manifest.json:ro" -e PHYBENCH_RELEASE_MANIFEST=/release/manifest.json)
fi
