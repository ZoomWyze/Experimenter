#!/usr/bin/env python
"""Physical plausibility audit for PhyBench USD assets.

Text-level analysis (no pxr).  Detects scene compositions that violate the
physical-world expectations the investor demo is supposed to sell:

  * Cyclorama geometry with schema-invalid ``extent`` arrays (pxr silently
    falls back to a 1 m cube).
  * Floating benches, floating BackWalls, floating instrument shells.
  * Missing or dangling material / shader connections.
  * Camera and light placements that intersect the bench top or leave the
    setup hovering over a void.

Usage:
    python tools/assets/audit_physical_plausibility.py                # all 25
    python tools/assets/audit_physical_plausibility.py TASK [TASK ...]
    python tools/assets/audit_physical_plausibility.py --json out.json
    python tools/assets/audit_physical_plausibility.py --severity WARN

Exit code: 0 = no ERROR findings, 1 = at least one ERROR finding.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))
ASSETS = ROOT / "assets"

DEV_TRACKED = [
    "batch_distillation_prep",
    "calorimeter_fault_diagnosis",
    "cantilever_elasticity_identification",
    "column_chromatography_prep",
    "conductometric_kinetics",
    "coupled_mode_identification",
    "damped_oscillator_identification",
    "double_slit_geometry_identification",
    "electrochemical_impedance_identification",
    "enzyme_inhibition_identification",
    "fruit_amino_acid_diagnosis",
    "hall_transport_identification",
    "hysteresis_memory_identification",
    "isotope_flux_identification",
    "michelson_refractivity_identification",
    "nmr_mixture_identification",
    "opamp_distortion_diagnosis",
    "photoelectric_effect_identification",
    "resistivity_interface_identification",
    "restriction_map_identification",
    "thermal_conductivity_identification",
    "venturi_meter_fault_diagnosis",
    "viscoelastic_recovery_identification",
]

# Tasks whose formal layout subLayers a binary bench.usdc: text scan cannot
# see BenchTop, so supply the observed world values manually.
MANUAL_LAYOUT = {
    "batch_distillation_prep": {"bench_top_z": 0.51, "shim": True},
    "resistivity_interface_identification": {
        "bench_bottom_z": -0.47,
        "bench_top_z": -0.47,
        "bench_x": (-24.0, 24.0),
        "bench_y": (-12.0, 12.0),
        "has_tile_wall": False,
        "shim": False,
    },
}

PRIM_RE = re.compile(r'^(\s*)def\s+(?:"?(\w+)"?\s+)?"([^"]+)"')
CLIPPING_RE = re.compile(r"clippingRange\s*=\s*\(\s*([-\d.]+)\s*,\s*([-\d.]+)\s*\)")
OUTDOOR_TASKS = {"resistivity_interface_identification"}


# --- parsing helpers -----------------------------------------------------


def _find_paren_array(text: str, start: int) -> str:
    depth = 0
    for i in range(start, len(text)):
        c = text[i]
        if c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                return text[start:i + 1]
    return ""


def _find_brace_block(text: str, start: int) -> str:
    depth = 0
    for i in range(start, len(text)):
        c = text[i]
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return text[start + 1:i]
    return ""


def _tuple_count(array_text: str) -> int:
    if not (array_text.startswith("(") and array_text.endswith(")")):
        return 0
    inner = array_text[1:-1].strip()
    if not inner:
        return 0
    count = 0
    depth = 0
    for c in inner:
        if c == "(":
            if depth == 0:
                count += 1
            depth += 1
        elif c == ")":
            depth -= 1
    return count


def _extent_tuple_values(array_text: str, index: int):
    if not array_text.startswith("("):
        return None
    inner = array_text[1:-1]
    seen = 0
    i = 0
    while i < len(inner):
        if inner[i] == "(":
            if seen == index:
                j = i
                depth = 0
                while j < len(inner):
                    if inner[j] == "(":
                        depth += 1
                    elif inner[j] == ")":
                        depth -= 1
                        if depth == 0:
                            break
                    j += 1
                nums = re.findall(r"[-+\d.eE]+", inner[i:j + 1])
                if len(nums) >= 2:
                    return float(nums[0]), float(nums[1])
                return None
            seen += 1
        i += 1
    return None


def _vec3(text: str):
    parts = [float(x) for x in re.findall(r"[-+0-9.eE]+", text)]
    if len(parts) < 3:
        parts = (parts + [0.0, 0.0, 0.0])[:3]
    return tuple(parts[:3])


def _prim_offsets(text: str) -> list[tuple[int, int, str, str, str]]:
    """Return (indent, byte_offset, kind, name, path) for each def prim."""
    out = []
    stack: list[tuple[int, str]] = []
    offset = 0
    for line in text.splitlines(keepends=True):
        m = PRIM_RE.match(line)
        if m:
            indent = len(m.group(1))
            kind = m.group(2) or "Xform"
            name = m.group(3)
            while stack and stack[-1][0] >= indent:
                stack.pop()
            prefix = "".join("/" + n for _, n in stack)
            path = prefix + "/" + name
            stack.append((indent, name))
            out.append((indent, offset, kind, name, path))
        offset += len(line)
    return out


def _prim_body(text: str, offset: int) -> str:
    brace = text.find("{", offset)
    if brace < 0:
        return ""
    return _find_brace_block(text, brace)


def _collect_paths(text: str) -> set[str]:
    return {p for _, _, _, _, p in _prim_offsets(text)}


# --- layout / demo analysis ----------------------------------------------


def _layout_bench_summary(task: str, text: str) -> dict:
    out = {
        "bench_bottom_z": 0.47,
        "bench_top_z": 0.51,
        "bench_x": (-2.1, 2.1),
        "bench_y": (-0.475, 0.475),
        "has_tile_wall": False,
        "tile_wall_y": 0.47,
        "tile_wall_top": 2.11,
        "shim": False,
    }
    if task in MANUAL_LAYOUT:
        out.update(MANUAL_LAYOUT[task])
        return out
    m = re.search(
        r'def Xform "Bench"[^{]*\{\s*double3 xformOp:translate\s*=\s*\(([^)]+)\)',
        text, re.S,
    )
    if m:
        tz = _vec3(m.group(1))[2]
        out["bench_bottom_z"] = tz
        out["bench_top_z"] = tz + 0.04
    m = re.search(
        r'def Mesh "BenchTop"[^}]*?float3\[\]\s+extent\s*=\s*\[\s*\(([^)]+)\)\s*,\s*\(([^)]+)\)\s*\]',
        text, re.S,
    )
    if m:
        mn = _vec3(m.group(1)); mx = _vec3(m.group(2))
        out["bench_x"] = (mn[0], mx[0])
        out["bench_y"] = (mn[1], mx[1])
        out["bench_top_z"] = out["bench_bottom_z"] + mx[2]
    if 'def Mesh "TileWall"' in text:
        out["has_tile_wall"] = True
        m = re.search(
            r'def Mesh "TileWall"[^}]*?float3\[\]\s+extent\s*=\s*\[\s*\(([^)]+)\)\s*,\s*\(([^)]+)\)\s*\]',
            text, re.S,
        )
        if m:
            mn = _vec3(m.group(1)); mx = _vec3(m.group(2))
            out["tile_wall_y"] = mn[1]
            out["tile_wall_top"] = out["bench_bottom_z"] + mx[2]
    return out


def _demo_cubes(text: str) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for _, off, kind, name, path in _prim_offsets(text):
        if kind != "Cube":
            continue
        block = _prim_body(text, off)
        entry = {"kind": kind, "path": path, "tuples": 0, "x": None, "z": None, "y": None}
        ext_m = re.search(r"float3\[\]\s+extent\s*=\s*\[\s*\(([^)]+)\)\s*,\s*\(([^)]+)\)\s*\]", block)
        if ext_m:
            entry["tuples"] = 2
            tm = re.search(r"xformOp:translate\s*=\s*\(([^)]+)\)", block)
            sm = re.search(r"xformOp:scale\s*=\s*\(([^)]+)\)", block)
            size = re.search(r"double size\s*=\s*([\d.eE+-]+)", block)
            t = _vec3(tm.group(1)) if tm else (0., 0., 0.)
            s = _vec3(sm.group(1)) if sm else (1., 1., 1.)
            half = float(size.group(1)) / 2 if size else 1.
            entry["x"] = (t[0] - abs(s[0])*half, t[0] + abs(s[0])*half)
            entry["y"] = (t[1] - abs(s[1])*half, t[1] + abs(s[1])*half)
            entry["z"] = (t[2] - abs(s[2])*half, t[2] + abs(s[2])*half)
        elif re.search(r"\bextent\s*=", block):
            entry["tuples"] = -1
        out[name] = entry
    return out


def _mesh_world_boxes(layout_text: str, bench_bottom_z: float) -> list[dict]:
    out = []
    for m in re.finditer(
        r'def Mesh "(\w+)"[^}]*?float3\[\]\s+extent\s*=\s*\[\s*\(([^)]+)\)\s*,\s*\(([^)]+)\)\s*\]',
        layout_text, re.S,
    ):
        mn = _vec3(m.group(2)); mx = _vec3(m.group(3))
        out.append({
            "name": m.group(1),
            "zmin_world": bench_bottom_z + mn[2],
            "zmax_world": bench_bottom_z + mx[2],
            "x": (mn[0], mx[0]),
            "y": (mn[1], mx[1]),
        })
    return out


def _camera_eyes(text: str):
    cams = []
    for m in re.finditer(r'def Camera "(\w+)"\s*\{(.*?)\n        \}', text, re.S):
        body = m.group(2)
        eye = None
        mx = re.search(r"\(\s*([-\d.]+),\s*([-\d.]+),\s*([-\d.]+),\s*1\s*\)\s*\)", body)
        if mx:
            eye = (float(mx.group(1)), float(mx.group(2)), float(mx.group(3)))
        cm = CLIPPING_RE.search(body)
        near = float(cm.group(1)) if cm else 0.01
        far = float(cm.group(2)) if cm else 100.0
        if eye is not None:
            cams.append((m.group(1), eye, (near, far)))
    return cams


def _rect_light_positions(text: str):
    out = []
    for m in re.finditer(r'def RectLight "(\w+)"\s*\{(.*?)\n        \}', text, re.S):
        body = m.group(2)
        tm = re.search(r"xformOp:translate\s*=\s*\(([^)]+)\)", body)
        im = re.search(r"inputs:intensity\s*=\s*([-\d.eE]+)", body)
        if tm:
            pos = _vec3(tm.group(1))
            intensity = float(im.group(1)) if im else 0.0
            out.append((m.group(1), pos, intensity))
    return out


def _xy_overlap(a: dict, b: dict) -> bool:
    ax0, ax1 = a["x"]; ay0, ay1 = a["y"]
    bx0, bx1 = b["x"]; by0, by1 = b["y"]
    return not (ax1 < bx0 or bx1 < ax0 or ay1 < by0 or by1 < ay0)


def _xy_overlap_with_margin(a: dict, b: dict, margin: float) -> bool:
    ax0, ax1 = a["x"]; ay0, ay1 = a["y"]
    bx0, bx1 = b["x"]; by0, by1 = b["y"]
    return not (ax1 + margin < bx0 or bx1 + margin < ax0
                or ay1 + margin < by0 or by1 + margin < ay0)


# --- checks --------------------------------------------------------------


def audit(task: str) -> list[dict]:
    findings: list[dict] = []
    demo = ASSETS / task / "layouts" / f"{task}_scene_demo.usda"
    layout = ASSETS / task / "layouts" / f"{task}_scene_layout.usda"
    if not demo.exists():
        return [{"severity": "ERROR", "code": "DEMO_MISSING", "msg": f"missing {demo}"}]
    if not layout.exists():
        findings.append({"severity": "WARN", "code": "LAYOUT_MISSING",
                         "msg": f"no formal layout {layout}"})

    demo_text = demo.read_text(encoding="utf-8", errors="replace")
    layout_text = layout.read_text(encoding="utf-8", errors="replace") if layout.exists() else ""
    bench = _layout_bench_summary(task, layout_text)
    outdoor = task in OUTDOOR_TASKS

    # Text fallback only. The composed USD auditor is authoritative.
    cubes = _demo_cubes(demo_text)
    for name, entry in cubes.items():
        if entry["tuples"] not in (0, 2):
            findings.append({
                "severity": "ERROR", "code": "EXTENT_ARITY",
                "msg": (f"{entry['kind']} '{name}' authors extent with {entry['tuples']} tuples; "
                        "USD requires float3[] extent = [(minX,minY,minZ), (maxX,maxY,maxZ)]. "
                        "Use size and transforms to change actual Cube geometry.")
            })
        elif entry["tuples"] == 0:
            findings.append({
                "severity": "WARN", "code": "EXTENT_UNAUTHORED",
                "msg": f"{entry['kind']} '{name}' has no extent attribute; renders at default size."
            })

    # 2. Dangling material:binding / shader connect paths.
    known_paths = _collect_paths(demo_text)
    if layout_text:
        known_paths |= _collect_paths(layout_text)
    for rel in re.finditer(r'rel\s+material:binding\s*=\s*<([^>]+)>', demo_text):
        target = rel.group(1).split(".")[0]
        if target not in known_paths:
            findings.append({"severity": "ERROR", "code": "DANGLING_BIND",
                             "msg": f"material:binding target {target} does not resolve."})
    for m in re.finditer(r'token\s+outputs:surface\.connect\s*=\s*<([^>]+)>', demo_text):
        target = m.group(1).split(".outputs:")[0].split(".inputs:")[0]
        if target not in known_paths:
            findings.append({"severity": "ERROR", "code": "DANGLING_CONNECT",
                             "msg": f"outputs:surface.connect target {target} does not resolve."})

    ground = cubes.get("Ground")
    backwall = cubes.get("BackWall")
    cabinet = cubes.get("BenchCabinet")
    if cabinet is None and 'def Xform "BenchCabinet"' in demo_text:
        plinth, top = cubes.get("ToePlinth"), cubes.get("Top")
        if plinth and top and plinth["z"] and top["z"]:
            cabinet = {"z": (plinth["z"][0], top["z"][1])}

    # 3. Floor must exist for indoor scenes; the bench must be supported.
    if not outdoor:
        if ground is None or ground["z"] is None:
            findings.append({
                "severity": "ERROR", "code": "FLOOR_MISSING",
                "msg": ("no Cube 'Ground' prim in the demo overlay: nothing catches shadows "
                        "and the horizon is empty.")
            })
        elif bench["bench_top_z"] - ground["z"][1] > 0.05:
            cab_top = cabinet["z"][1] if cabinet and cabinet["z"] else None
            cab_bot = cabinet["z"][0] if cabinet and cabinet["z"] else None
            covers = (
                cab_top is not None and cab_bot is not None
                and cab_bot <= ground["z"][1] + 1e-3
                and cab_top >= bench["bench_top_z"] - 0.05
            )
            if not covers:
                findings.append({
                    "severity": "ERROR", "code": "BENCH_FLOATING",
                    "msg": (f"formal bench surface at world z={bench['bench_top_z']:.3f} but demo "
                            f"ground top is z={ground['z'][1]:.3f} with no BenchCabinet bridging "
                            "the gap; bench appears to hover.")
                })

    # 4. BackWall must sit on the ground plane.
    if not outdoor and backwall and backwall["z"] and ground and ground["z"]:
        seam = backwall["z"][0] - ground["z"][1]
        if seam > 0.01:
            findings.append({
                "severity": "ERROR", "code": "BACKWALL_FLOATING",
                "msg": (f"demo BackWall spans z=[{backwall['z'][0]:.3f}, {backwall['z'][1]:.3f}] "
                        f"while ground top is z={ground['z'][1]:.3f}: wall bottom floats "
                        f"{seam*100:.1f} cm above the floor, opening a black seam behind the setup.")
            })

    # 5. BackWall must be behind the bench footprint.
    if not outdoor and backwall and backwall["y"]:
        if backwall["y"][0] < bench["bench_y"][1]:
            findings.append({
                "severity": "ERROR", "code": "BACKWALL_INTERSECTS_BENCH",
                "msg": (f"demo BackWall starts at y={backwall['y'][0]:.3f} but the bench footprint "
                        f"extends to y={bench['bench_y'][1]:.3f}: wall slices through the setup.")
            })

    # 6. If the formal layout has a TileWall, the demo wall must sit BEHIND it.
    if bench["has_tile_wall"] and backwall and backwall["y"] and not outdoor:
        if backwall["y"][0] <= bench["tile_wall_y"]:
            findings.append({
                "severity": "ERROR", "code": "BACKWALL_ZFIGHT",
                "msg": (f"demo BackWall y=[{backwall['y'][0]:.3f}, {backwall['y'][1]:.3f}] is at or "
                        f"in front of the formal TileWall y={bench['tile_wall_y']:.3f}: z-fighting.")
            })

    # 7. Instrument shells floating in the formal layout.
    if not outdoor and not bench["shim"]:
        meshes = _mesh_world_boxes(layout_text, bench["bench_bottom_z"])
        demo_cubes = _demo_cubes(demo_text)
        demo_supports = [
            {"name": name, "x": item["x"], "y": item["y"],
             "zmin_world": item["z"][0], "zmax_world": item["z"][1]}
            for name, item in demo_cubes.items()
            if item["x"] is not None and item["y"] is not None and item["z"] is not None
        ]
        instruments = [m for m in meshes if m["name"] not in ("BenchTop", "TileWall")]
        wall_z_top = bench["tile_wall_top"]
        wall_y = bench["tile_wall_y"] if bench["has_tile_wall"] else None
        floaters = []
        for inst in instruments:
            gap = inst["zmin_world"] - bench["bench_top_z"]
            if gap <= 0.05:
                continue  # within 5 cm of the bench surface -> treat as resting
            # Wall-anchored: mesh's rear y face is at (or past) the tile
            # wall plane and its z stays within the wall's vertical range.
            if wall_y is not None and inst["y"][1] >= wall_y - 0.005 \
                    and inst["zmin_world"] >= bench["bench_top_z"] \
                    and inst["zmax_world"] <= wall_z_top + 0.05:
                continue
            # Support = any other mesh whose 3D AABB intersects the vertical
            # column dropping from inst's xy footprint down to the bench
            # surface (2 cm of xy slack tolerates flush-mounted displays).
            col_lo_z = bench["bench_top_z"] - 1e-3
            col_hi_z = inst["zmin_world"] + 1e-2
            supported = False
            for other in instruments + demo_supports:
                if other is inst:
                    continue
                if other["zmax_world"] < col_lo_z or other["zmin_world"] > col_hi_z:
                    continue
                if _xy_overlap_with_margin(other, inst, margin=0.02):
                    supported = True
                    break
            if supported:
                continue
            floaters.append(inst)
        # Cap at 5 warnings per task: usually one unsupported shell drags
        # its whole display/stand family along, so a longer list adds noise
        # without new information.
        for inst in floaters[:5]:
            findings.append({
                "severity": "WARN", "code": "INSTRUMENT_FLOATING",
                "msg": (f"Mesh '{inst['name']}' bottom at world z={inst['zmin_world']:.3f} sits "
                        f"{(inst['zmin_world'] - bench['bench_top_z']) * 100:.1f} cm above the bench "
                        f"surface ({bench['bench_top_z']:.3f}) with no supporting mesh or wall.")
            })
        if len(floaters) > 5:
            findings.append({
                "severity": "INFO", "code": "INSTRUMENT_FLOATING_TRUNCATED",
                "msg": f"{len(floaters) - 5} additional unsupported meshes suppressed."
            })

    # 8. Camera eye below bench surface → near-clip intersects.
    for name, eye, (near, _) in _camera_eyes(demo_text):
        if not outdoor and eye[2] < bench["bench_top_z"] + near:
            findings.append({
                "severity": "WARN", "code": "CAMERA_INSIDE_BENCH",
                "msg": (f"{name} eye z={eye[2]:.3f} is below the bench top "
                        f"{bench['bench_top_z']:.3f}: near-clip plane intersects the setup.")
            })

    # 9. RectLight under the bench surface → lights the underside.
    for name, pos, _intensity in _rect_light_positions(demo_text):
        if not outdoor and pos[2] < bench["bench_top_z"]:
            findings.append({
                "severity": "ERROR", "code": "LIGHT_INSIDE_BENCH",
                "msg": (f"RectLight '{name}' at z={pos[2]:.3f} sits below the bench top "
                        f"({bench['bench_top_z']:.3f}): instruments appear silhouetted.")
            })

    # 10. Formal layout meshes without a material binding → default gray.
    if layout_text:
        for m in re.finditer(
            r'def Mesh "(\w+)"(.*?)(?=\n\s+def Mesh |\n\s+\})',
            layout_text, re.S,
        ):
            body = m.group(2)
            if "rel material:binding" not in body and "MaterialBindingAPI" not in body:
                findings.append({
                    "severity": "WARN", "code": "MESH_UNBOUND",
                    "msg": f"Mesh '{m.group(1)}' has no material binding; renders default gray."
                })

    return findings


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tasks", nargs="*", help="task ids; default: all 25 dev-tracked experiments")
    parser.add_argument("--json", help="write findings JSON to this path")
    parser.add_argument("--severity", default="INFO", choices=["INFO", "WARN", "ERROR"],
                        help="minimum severity to print")
    args = parser.parse_args()

    order = {"INFO": 0, "WARN": 1, "ERROR": 2}
    min_sev = order[args.severity]
    if args.tasks:
        tasks = args.tasks
    else:
        from phybench.tasks import BUILTIN_TASKS
        tasks = list(BUILTIN_TASKS.ids())
    all_findings: dict[str, list[dict]] = {}
    errors = 0
    for task in tasks:
        f = audit(task)
        all_findings[task] = f
        for item in f:
            if order[item["severity"]] >= min_sev:
                if item["severity"] == "ERROR":
                    errors += 1
                print(f"[{task}] {item['severity']}: {item['code']} — {item['msg']}")
    if args.json:
        Path(args.json).write_text(json.dumps(all_findings, indent=2), encoding="utf-8")
    print(f"SUMMARY: {len(tasks)} task(s), {errors} error(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
