#!/usr/bin/env python3
"""Export portable RTX evidence previews without discarding source captures."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path

from PIL import Image, ImageStat


EXPECTED_VIEWS = {
    "string_resonance_identification": (
        "view01-overview.png",
        "view02-instruments.png",
        "view03-generator.png",
        "view04-tension_meter.png",
        "view05-length_scale.png",
        "view06-string_profile.png",
        "view07-string_phase_0.png",
        "view08-string_phase_90.png",
    ),
    "gas_seal_diagnosis": (
        "view01-overview.png",
        "view02-instruments.png",
        "view03-pressure_gauge.png",
        "view04-volume_scale.png",
        "view05-gas_thermometer.png",
        "view06-timer.png",
    ),
}


def digest(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def parse_group(name: str) -> tuple[str, str] | None:
    match = re.fullmatch(r"independent-(.+)-L([123])-s(\d+)", name)
    if not match or match.group(1) not in EXPECTED_VIEWS:
        return None
    return match.group(1), "L" + match.group(2)


def export(source: Path, output: Path) -> dict:
    rows = []
    groups = []
    failures = []
    for directory in sorted(source.glob("independent-*")):
        parsed = parse_group(directory.name)
        if not parsed or not directory.is_dir():
            continue
        task, difficulty = parsed
        originals = sorted(directory.glob("*.png"))
        present_views = {path.name for path in originals}
        missing = [name for name in EXPECTED_VIEWS[task] if name not in present_views]
        group_failures = [f"missing final view: {name}" for name in missing]
        for original in originals:
            relative = original.relative_to(source).with_suffix(".jpg")
            preview = output / relative
            preview.parent.mkdir(parents=True, exist_ok=True)
            with Image.open(original) as opened:
                image = opened.convert("RGB")
                width, height = image.size
                luminance = image.convert("L")
                stats = ImageStat.Stat(luminance)
                mean = float(stats.mean[0])
                maximum = max(luminance.getextrema())
                image.save(preview, "JPEG", quality=92, subsampling=0, optimize=True)
            with Image.open(preview) as check:
                check.verify()
            if (width, height) != (1280, 720):
                group_failures.append(f"unexpected dimensions: {relative} {width}x{height}")
            if maximum < 8 or mean < 3:
                group_failures.append(f"black or near-black frame: {relative}")
            rows.append({
                "task": task,
                "difficulty": difficulty,
                "original": "/workspace/phybench/runs/studio/" + original.relative_to(source).as_posix(),
                "preview": relative.as_posix(),
                "width": width,
                "height": height,
                "luminance_mean": round(mean, 3),
                "luminance_max": int(maximum),
                "original_sha256": digest(original),
                "preview_sha256": digest(preview),
            })
        groups.append({
            "task": task,
            "difficulty": difficulty,
            "directory": directory.name,
            "png_frames": len(originals),
            "expected_final_views": list(EXPECTED_VIEWS[task]),
            "missing_final_views": missing,
            "status": "passed" if not group_failures else "failed",
            "problems": sorted(set(group_failures)),
        })
        failures.extend(group_failures)
    if not groups:
        raise RuntimeError(f"no RTX capture groups found under {source}")
    report = {
        "schema": "ai4s-experimenter.rtx-evidence-export.v1",
        "source_root": "/workspace/phybench/runs/studio",
        "preview_format": "JPEG quality 92, subsampling 0, original resolution",
        "original_retained_on_server": True,
        "group_count": len(groups),
        "frame_count": len(rows),
        "groups": groups,
        "frames": rows,
        "status": "passed" if not failures else "failed",
        "problems": sorted(set(failures)),
    }
    (output / "manifest.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = export(args.source.resolve(), args.output.resolve())
    print(json.dumps({key: report[key] for key in ("status", "group_count", "frame_count", "problems")}))
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
