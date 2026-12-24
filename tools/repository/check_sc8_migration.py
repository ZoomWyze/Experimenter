"""Private WSL2 numerical regressions. Use the same public APIs as check_p0_paths."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import platform
import sys
import traceback

from phybench_v2 import KERNEL_VERSION
from phybench_v2.labs.p0 import REBUILT
from phybench_v2.registry import load_formal_50_ids
from tools.repository.check_p0_paths import LEVELS, run
from tools.repository.check_p0_mechanisms import audit


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--seeds", type=int, default=40, choices=range(1, 41))
    args = parser.parse_args()
    if "wsl2" not in platform.release().lower():
        parser.error("WSL2 required")
    if "phybench" in sys.modules:
        raise RuntimeError("SC8 development replay unexpectedly imported the legacy package")
    sys.modules["phybench"] = None
    if len(REBUILT) != 8 or not set(REBUILT) <= set(load_formal_50_ids()):
        raise RuntimeError("selection drift")
    args.out.mkdir(exist_ok=False)
    failures = 0
    with (args.out / "results.jsonl").open("x", encoding="utf-8") as log:
        for seed in range(args.seeds):
            fits = audit([seed])
            for task in sorted(REBUILT):
                rows = fits[task]
                for left, right in ((0, 1), (2, 3)):
                    for key in ("x", "displayed", "ranges"):
                        if rows[left].get(key) != rows[right].get(key):
                            raise RuntimeError((task, seed, "recovered pairing", key))
                for level, fit in zip(LEVELS, rows, strict=True):
                    row = dict(task=task, seed=seed, level=level, kernel=KERNEL_VERSION,
                               track="cli", formal=False, agent=False, fit=fit, ok=False)
                    try:
                        run(task, seed, level, row)
                        row["ok"] = fit["passed"] and (
                            level in ("L1", "L3") or row.get("missed_review_rejected") is True
                        )
                    except Exception:
                        row["error"] = traceback.format_exc()
                    if not row["ok"]:
                        failures += 1
                        print("failed", task, seed, level, row.get("failed_components"), flush=True)
                    log.write(json.dumps(row, allow_nan=False, default=str) + "\n")
            log.flush()
            print("seed", seed, "cumulative failures", failures, flush=True)
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())
