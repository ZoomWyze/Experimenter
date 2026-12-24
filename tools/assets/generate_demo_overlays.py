"""Generate investor-review overlay layers for the newly-added experiments.

Each overlay references the formal scoring layout and adds ONLY decorative
geometry, cameras, lights, and materials.  No formal prim is edited.

Physical-plausibility rules enforced by this generator:
  * Cubes use size=1 and explicit scale/translation for actual geometry.
    Extent is two float3 bounds; it is metadata, not a shape control.
  * Ground plane top surface sits at world z = 0 for bench scenes and at
    world z = -0.47 for the outdoor resistivity terrain.
  * BenchSupport fills the 47 cm void between the ground and the elevated
    ``Bench`` Xform, so the bench no longer floats.
  * BackWall rests on the ground (bottom z == ground top z) and extends
    above any formal TileWall to avoid a black seam behind the setup.
  * Light rigs stay above the bench top and outside the demo camera's
    near-clip envelope.

The cyclorama is collision-free (no PhysicsCollisionAPI) so it cannot
interfere with benchmark runtime.
"""
from __future__ import annotations

import math
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC_ROOT = ROOT / "src/phybench/tasks"
ASSET_ROOT = ROOT / "assets"

TASKS = [
    "batch_distillation_prep", "calorimeter_fault_diagnosis",
    "cantilever_elasticity_identification", "column_chromatography_prep",
    "conductometric_kinetics", "coupled_mode_identification",
    "damped_oscillator_identification", "double_slit_geometry_identification",
    "electrochemical_impedance_identification",
    "enzyme_inhibition_identification", "fruit_amino_acid_diagnosis",
    "hall_transport_identification", "hysteresis_memory_identification",
    "isotope_flux_identification",
    "michelson_refractivity_identification", "nmr_mixture_identification",
    "opamp_distortion_diagnosis", "photoelectric_effect_identification",
    "resistivity_interface_identification", "restriction_map_identification",
    "thermal_conductivity_identification", "venturi_meter_fault_diagnosis",
    "viscoelastic_recovery_identification",
    "acid_base_liquid_liquid_extraction", "ammeter_calibration_fault",
    "buffer_prep", "calorimetry", "circuit", "collision_1d",
    "competitive_adsorption_identification", "coupled_assay_diagnosis",
    "gas_seal_diagnosis", "gravity", "ph_meter_fault",
    "powder_lattice_identification", "rc_circuit_fault", "reactor_mixing_diagnosis",
    "refraction", "spectral_mixture_prep",
    "string_resonance_identification", "titration",
    "battery_polarization_diagnosis", "bell_correlation_identification",
    "solid_state_spinel_preparation",
    "enzyme_fractionation_prep", "friction", "isopentyl_acetate_prep",
    "membrane_transport_identification",
]

OUTDOOR = {"resistivity_interface_identification"}

SUPPORT_COLUMNS = {
    "cantilever_elasticity_identification": [
        ("ProbeSupport", (0.125, 0.135), (-0.005, 0.005), (0.51, 0.655)),
    ],
    "protein_working_solution_prep": [
        ("DisplaySupport", (0.36, 0.58), (-0.215, -0.165), (0.51, 0.648)),
    ],
    "refraction": [
        ("TopPlateSupport", (-0.02, 0.02), (0.20, 0.23), (0.51, 0.968)),
    ],
}

# When a task's formal layout is a 138-byte shim that subLayers a binary
# bench.usdc, the text scan can't see the bench geometry.  Provide manual
# overrides keyed by task id.
MANUAL_BENCH: dict[str, dict] = {
    "batch_distillation_prep": {
        "bench_x": (-2.1, 2.1),
        "bench_y": (-0.475, 0.475),
        "bench_bottom_z": 0.47,
        "bench_top_z": 0.51,
        "has_tile_wall": True,
    },
    "resistivity_interface_identification": {
        "bench_x": (-24.0, 24.0),
        "bench_y": (-12.0, 12.0),
        "bench_bottom_z": -0.47,
        "bench_top_z": -0.47,
        "has_tile_wall": False,
    },
}

# Manual camera-view overrides for tasks whose assets.py builds the tuple
# from local variables (regex extraction cannot see them).
OVERRIDES: dict[str, list[tuple[list[float], list[float]]]] = {}

_PAIR_RE = re.compile(r"return\s*\(\s*\[([^\]]+?)\]\s*,\s*\[([^\]]+?)\]\s*\)")
_BLOCK_RE = re.compile(
    r"def camera_view\([^:]*\):(.*?)(?=^    def |^class |\Z)", re.S | re.M
)


def _vec(text: str):
    try:
        return [float(x.strip()) for x in text.split(",")]
    except ValueError:
        return None


def extract_views(task: str):
    if task in OVERRIDES:
        return OVERRIDES[task]
    path = SRC_ROOT / task / "assets.py"
    if not path.exists():
        return []
    text = path.read_text(encoding="utf-8")
    m = _BLOCK_RE.search(text)
    if not m:
        return []
    pairs = []
    seen = set()
    for eye, target in _PAIR_RE.findall(m.group(1)):
        e = _vec(eye)
        t = _vec(target)
        if not e or not t:
            continue
        key = tuple(e) + tuple(t)
        if key in seen:
            continue
        seen.add(key)
        pairs.append((e, t))
    return pairs


def default_views(task: str):
    pairs = extract_views(task)
    if not pairs:
        # Legacy tasks without an asset camera contract still need a stable
        # review overlay. Keep the camera outside the apparatus and aim at the
        # center of the standard bench footprint.
        overview = ([2.4, -2.6, 1.8], [0.0, 0.0, 0.55])
        closeup = ([1.1, -1.3, 1.1], [0.0, 0.0, 0.65])
        instruments = ([0.9, -1.8, 1.0], [0.0, 0.0, 0.62])
        return overview, closeup, instruments
    overview = pairs[-1] if len(pairs) > 1 else pairs[0]
    if len(pairs) >= 2:
        closeup = pairs[0]
    else:
        closeup = _scale_eye(overview, 0.45)
    if len(pairs) >= 3:
        instruments = pairs[1]
    else:
        instruments = _face_view(overview)
    return overview, closeup, instruments


def _scale_eye(pair, factor):
    eye, target = pair
    e = [eye[i] + (target[i] - eye[i]) * (1 - factor) for i in range(3)]
    return e, list(target)


def _face_view(pair):
    eye, target = pair
    dx = target[0] - eye[0]
    dy = target[1] - eye[1]
    new_eye = [eye[0] + dx * 0.6, eye[1] + dy * 0.6, eye[2] - 0.05]
    new_target = [target[0], target[1], target[2] + 0.02]
    return new_eye, new_target


def look_at(eye, target):
    ex, ey, ez = eye
    tx, ty, tz = target
    bx, by, bz = ex - tx, ey - ty, ez - tz
    n = math.sqrt(bx * bx + by * by + bz * bz)
    if n == 0:
        raise ValueError("degenerate camera")
    bx, by, bz = bx / n, by / n, bz / n
    up = (0.0, 0.0, 1.0)
    rx = up[1] * bz - up[2] * by
    ry = up[2] * bx - up[0] * bz
    rz = up[0] * by - up[1] * bx
    rn = math.sqrt(rx * rx + ry * ry + rz * rz)
    if rn < 1e-6:
        up = (0.0, 1.0, 0.0)
        rx = up[1] * bz - up[2] * by
        ry = up[2] * bx - up[0] * bz
        rz = up[0] * by - up[1] * bx
        rn = math.sqrt(rx * rx + ry * ry + rz * rz)
    rx, ry, rz = rx / rn, ry / rn, rz / rn
    ux = by * rz - bz * ry
    uy = bz * rx - bx * rz
    uz = bx * ry - by * rx
    return (rx, ry, rz), (ux, uy, uz), (bx, by, bz)


def _f10(v):
    return f"{v:.10f}"


def _f4(v):
    return f"{v:.4f}"


def _f6(v):
    return f"{v:.6f}"


def camera_prim(name, eye, target, focal, near, far, dof=False):
    right, upv, back = look_at(eye, target)
    mat = (
        f"( ({_f10(right[0])}, {_f10(right[1])}, {_f10(right[2])}, 0),"
        f" ({_f10(upv[0])}, {_f10(upv[1])}, {_f10(upv[2])}, 0),"
        f" ({_f10(back[0])}, {_f10(back[1])}, {_f10(back[2])}, 0),"
        f" ({_f6(eye[0])}, {_f6(eye[1])}, {_f6(eye[2])}, 1) )"
    )
    lines = [
        f'        def Camera "{name}"',
        "        {",
        f"            float2 clippingRange = ({_f4(near)}, {_f4(far)})",
        f"            float focalLength = {focal}",
        "            float focusDistance = 1.25" if dof else "            float focusDistance = -1",
        "            float fStop = 2.8" if dof else "            float fStop = 5.6",
        "            float horizontalAperture = 20.955",
        "            float verticalAperture = 15.290624",
        f"            matrix4d xformOp:transform = {mat}",
        '            uniform token[] xformOpOrder = ["xformOp:transform"]',
        "        }",
    ]
    return "\n".join(lines)


def read_bench_info(task: str) -> dict:
    """Scan the formal layout for bench geometry. Falls back to conservative
    defaults if the file is a subLayers shim or lacks BenchTop."""
    info = {
        "bench_x": (-2.1, 2.1),
        "bench_y": (-0.475, 0.475),
        "bench_bottom_z": 0.47,
        "bench_top_z": 0.51,
        "has_tile_wall": False,
        "tile_wall_y": 0.47,
        "tile_wall_top": 2.11,
    }
    if task in MANUAL_BENCH:
        info.update(MANUAL_BENCH[task])
        return info
    layout = ASSET_ROOT / task / "layouts" / f"{task}_scene_layout.usda"
    text = layout.read_text(encoding="utf-8", errors="replace") if layout.exists() else ""
    m = re.search(
        r'def Xform "Bench"[^{]*\{\s*double3 xformOp:translate\s*=\s*\(([^)]+)\)',
        text, re.S,
    )
    if m:
        parts = _vec(m.group(1))
        if parts and len(parts) == 3:
            info["bench_bottom_z"] = parts[2]
            info["bench_top_z"] = parts[2] + 0.04
    m = re.search(
        r'def Mesh "BenchTop"[^}]*?float3\[\]\s+extent\s*=\s*\[\s*\(([^)]+)\)\s*,\s*\(([^)]+)\)\s*\]',
        text, re.S,
    )
    if m:
        mn = _vec(m.group(1)); mx = _vec(m.group(2))
        if mn and mx and len(mn) == 3 and len(mx) == 3:
            info["bench_x"] = (mn[0], mx[0])
            info["bench_y"] = (mn[1], mx[1])
            info["bench_bottom_z"] = info["bench_bottom_z"] + mn[2]
            info["bench_top_z"] = info["bench_bottom_z"] + (mx[2] - mn[2])
    if 'def Mesh "TileWall"' in text:
        info["has_tile_wall"] = True
        m = re.search(
            r'def Mesh "TileWall"[^}]*?float3\[\]\s+extent\s*=\s*\[\s*\(([^)]+)\)\s*,\s*\(([^)]+)\)\s*\]',
            text, re.S,
        )
        if m:
            mn = _vec(m.group(1)); mx = _vec(m.group(2))
            if mn and mx and len(mn) == 3 and len(mx) == 3:
                info["tile_wall_y"] = mn[1]
                info["tile_wall_top"] = info["bench_bottom_z"] + mx[2]
    return info


def cube_block(name: str, x_range, y_range, z_range, translate, material_path: str) -> str:
    """Emit a unit cube transformed to the requested physical bounds."""
    ranges = (x_range, y_range, z_range)
    scale = [hi - lo for lo, hi in ranges]
    if any(value <= 0 for value in scale):
        raise ValueError(f'{name}: cube dimensions must be positive')
    center = [(lo + hi) / 2 + translate[i] for i, (lo, hi) in enumerate(ranges)]
    lines = [
        f'        def Cube "{name}"',
        '        (prepend apiSchemas = ["MaterialBindingAPI"])',
        "        {",
        '            double size = 1',
        '            float3[] extent = [(-0.5, -0.5, -0.5), (0.5, 0.5, 0.5)]',
        f'            double3 xformOp:translate = ({_f6(center[0])}, {_f6(center[1])}, {_f6(center[2])})',
        f'            double3 xformOp:scale = ({_f6(scale[0])}, {_f6(scale[1])}, {_f6(scale[2])})',
        '            uniform token[] xformOpOrder = ["xformOp:translate", "xformOp:scale"]',
        f'            rel material:binding = <{material_path}>',
        "        }",
    ]
    return "\n".join(lines)


def cabinet_block(x_range, y_range, z_range):
    """Panel-built underbench cabinet; no solid block behind the door seams."""
    x0,x1 = x_range
    y0,y1 = y_range
    z0,z1 = z_range
    thickness = .012
    toe = min(.055, (z1-z0)*.14)
    sections = max(1, math.ceil((x1-x0)/.60))
    width = (x1-x0)/sections
    parts = ['        def Xform "BenchCabinet"', '        {']
    def panel(name, xr, yr, zr, metal=False):
        mat = '/World/Backdrop/HardwareSurface' if metal else '/World/Backdrop/CabinetSurface'
        parts.append(cube_block(name,xr,yr,zr,(0,0,0),mat))
    panel('ToePlinth',(x0+.02,x1-.02),(y0+.045,y1-.015),(z0,z0+toe))
    panel('Bottom',(x0,x1),(y0+.012,y1),(z0+toe,z0+toe+thickness))
    panel('Top',(x0,x1),(y0+.012,y1),(z1-thickness,z1))
    panel('Back',(x0,x1),(y1-thickness,y1),(z0+toe+thickness,z1-thickness))
    for i in range(sections+1):
        x = x0+i*width
        a = x if i == 0 else x-thickness if i == sections else x-thickness/2
        panel(f'Side{i}',(a,a+thickness),(y0+.012,y1-thickness),(z0+toe+thickness,z1-thickness))
    gap=.003
    drawer_h=min(.105,(z1-z0)*.25)
    split=z1-thickness-drawer_h
    for i in range(sections):
        a,b=x0+i*width+thickness,x0+(i+1)*width-thickness
        panel(f'Drawer{i}',(a+gap,b-gap),(y0,y0+thickness),(split+gap,z1-thickness-gap))
        panel(f'Door{i}',(a+gap,b-gap),(y0,y0+thickness),(z0+toe+thickness+gap,split-gap))
        panel(f'Shelf{i}',(a,b),(y0+.025,y1-thickness),(split-thickness,split))
        for label,z in (('Drawer',split+drawer_h*.5),('Door',split-.035)):
            mid=(a+b)/2
            panel(f'{label}Handle{i}',(mid-.045,mid+.045),(y0-.022,y0-.014),(z-.004,z+.004),True)
            for j,x in enumerate((mid-.038,mid+.038)):
                panel(f'{label}HandleMount{i}_{j}',(x-.004,x+.004),(y0-.014,y0),(z-.004,z+.004),True)
    parts.append('        }')
    return '\n'.join(parts)


def material_block(name: str, diffuse, metallic: float, roughness: float, extra: str = "") -> str:
    lines = [
        f'        def Material "{name}Surface"',
        "        {",
        f'            token outputs:surface.connect = </World/Backdrop/{name}Surface/{name}Shader.outputs:surface>',
            "",
        f'            def Shader "{name}Shader"',
        "            {",
        '                uniform token info:id = "UsdPreviewSurface"',
        f'                color3f inputs:diffuseColor = ({diffuse[0]}, {diffuse[1]}, {diffuse[2]})',
        f"                float inputs:metallic = {metallic}",
        f"                float inputs:roughness = {roughness}",
        "                token outputs:surface",
        "            }",
        "        }",
    ]
    if extra:
        lines.append(extra)
    return "\n".join(lines)


def build(task: str) -> str:
    overview, closeup, instruments = default_views(task)
    outdoor = task in OUTDOOR
    near = 0.5 if outdoor else 0.01
    far = 500.0 if outdoor else 100.0
    focal_over = 28 if outdoor else 40
    focal_close = 50 if outdoor else 65
    focal_instr = 40 if outdoor else 55

    bench = read_bench_info(task)
    bx0, bx1 = bench["bench_x"]
    by0, by1 = bench["bench_y"]
    bench_bottom = bench["bench_bottom_z"]
    bench_top = bench["bench_top_z"]

    # Ground surface z: place slightly below the bench so the BenchSupport
    # meets the ground cleanly.  Outdoor terrain already provides the floor,
    # so we skip emitting a Ground slab there (avoids z-fighting).
    ground_top = 0.0
    ground_thickness = 0.02
    ground_bottom = ground_top - ground_thickness

    # Cyclorama widths: cover the bench plus margin so no void shows past
    # the frame.
    margin = 3.5 if not outdoor else 10.0
    gx0 = min(bx0, 0.0) - margin
    gx1 = max(bx1, 0.0) + margin
    gy0 = min(by0, 0.0) - margin
    gy1 = max(by1, 0.0) + margin

    # BackWall sits behind the setup. If a formal TileWall exists, place the
    # demo wall behind it and taller; otherwise place it just past the bench.
    wall_y = (bench["tile_wall_y"] + 0.10) if bench["has_tile_wall"] else (by1 + 0.15)
    if outdoor:
        wall_y = by1 + 1.0
    wall_z_top = max(bench["tile_wall_top"], bench_top) + (0.10 if bench["has_tile_wall"] else 0.6)
    if outdoor:
        wall_z_top = bench_top + 24.0
    wall_z_bottom = bench_top if outdoor else ground_top
    wall_thickness = 0.01 if not outdoor else 0.05

    # Lights: for indoor benches the key sits 60 cm above bench top, rim
    # at 45 cm above; outdoor uses the same shape scaled up.
    tx, ty, tz = overview[1]
    if outdoor:
        dome_int, key_int, rim_int = 1200, 25000, 18000
        kw, kh = 10.0, 8.0
        rw, rh = 8.0, 6.0
        kx, ky, kz = tx + 15.0, ty - 18.0, bench_top + 25.0
        rx, ry, rz = tx - 20.0, ty + 14.0, bench_top + 22.0
    else:
        dome_int, key_int, rim_int = 800, 3200, 2200
        kw, kh = 1.5, 1.0
        rw, rh = 1.0, 0.7
        kx, ky, kz = tx + 1.2, ty - 1.1, bench_top + 1.5
        rx, ry, rz = tx - 1.1, ty + 0.9, bench_top + 1.2

    body: list[str] = []
    body.append("#usda 1.0")
    body.append("(")
    body.append('    defaultPrim = "World"')
    body.append('    doc = "Investor-review overlay. References the scoring layout and adds cameras, a cinematic light rig, and a decorative cyclorama. No physics or material changes to the formal layout."')
    body.append("    metersPerUnit = 1")
    body.append('    upAxis = "Z"')
    body.append(")")
    body.append("")
    body.append('def Xform "World"')
    body.append("(")
    body.append(f"    references = @{task}_scene_layout.usda@</World>")
    body.append(")")
    body.append("{")
    body.append('    def Scope "ReviewLayer"')
    body.append("    {")
    body.append(camera_prim("OverviewCamera", overview[0], overview[1], focal_over, near, far, dof=False))
    body.append("")
    body.append(camera_prim("CloseupCamera", closeup[0], closeup[1], focal_close, near, far, dof=True))
    body.append("")
    body.append(camera_prim("InstrumentsCamera", instruments[0], instruments[1], focal_instr, near, far, dof=True))
    body.append("    }")
    body.append("")
    body.append('    def Scope "DemoLighting"')
    body.append("    {")
    body.append('        def DomeLight "Sky"')
    body.append("        {")
    body.append("            color3f inputs:color = (0.98, 0.99, 1.0)")
    body.append(f"            float inputs:intensity = {dome_int}")
    body.append("        }")
    body.append("")
    body.append('        def RectLight "Key"')
    body.append("        {")
    body.append("            color3f inputs:color = (1.0, 0.93, 0.82)")
    body.append(f"            float inputs:height = {_f4(kh)}")
    body.append(f"            float inputs:intensity = {key_int}")
    body.append(f"            float inputs:width = {_f4(kw)}")
    body.append(f"            double3 xformOp:translate = ({_f4(kx)}, {_f4(ky)}, {_f4(kz)})")
    body.append('            uniform token[] xformOpOrder = ["xformOp:translate"]')
    body.append("        }")
    body.append("")
    body.append('        def RectLight "Rim"')
    body.append("        {")
    body.append("            color3f inputs:color = (0.68, 0.82, 1.0)")
    body.append(f"            float inputs:height = {_f4(rh)}")
    body.append(f"            float inputs:intensity = {rim_int}")
    body.append(f"            float inputs:width = {_f4(rw)}")
    body.append(f"            double3 xformOp:translate = ({_f4(rx)}, {_f4(ry)}, {_f4(rz)})")
    body.append('            uniform token[] xformOpOrder = ["xformOp:translate"]')
    body.append("        }")
    body.append("    }")
    body.append("")
    body.append('    def Scope "Backdrop"')
    body.append("    {")
    body.append(material_block("Backdrop", (0.08, 0.08, 0.10), 0.0, 0.75))
    cabinet_z_top = bench_bottom
    if not outdoor:
        body.append("")
        body.append(material_block("Floor", (0.12, 0.12, 0.14), 0.0, 0.85))
        body.append("")
        body.append(material_block("Cabinet", (0.16, 0.23, 0.27), 0.15, 0.36))
        body.append(material_block("Hardware", (0.55, 0.59, 0.62), 0.85, 0.24))
        body.append("")
        # Ground: thin slab whose top surface equals ground_top.
        body.append(cube_block(
            "Ground",
            (gx0, gx1), (gy0, gy1), (ground_bottom, ground_top),
            (0.0, 0.0, 0.0),
            "/World/Backdrop/FloorSurface",
        ))
        for name, x_range, y_range, z_range in SUPPORT_COLUMNS.get(task, []):
            body.append("")
            body.append(cube_block(
                name, x_range, y_range, z_range, (0.0, 0.0, 0.0),
                "/World/Backdrop/CabinetSurface",
            ))
    body.append("")
    # BackWall: bottom at ground_top (indoor) or terrain surface (outdoor)
    # so the seam between wall and floor is invisible.
    body.append(cube_block(
        "BackWall",
        (gx0, gx1),
        (wall_y - wall_thickness, wall_y + wall_thickness),
        (wall_z_bottom, wall_z_top),
        (0.0, 0.0, 0.0),
        "/World/Backdrop/BackdropSurface",
    ))
    if not outdoor and cabinet_z_top > ground_top + 1e-6:
        body.append("")
        # BenchCabinet: fills the vertical void under the elevated bench so
        # the bench top and its instruments no longer appear to hover.
        inset = 0.05
        cab_x = (bx0 + inset, bx1 - inset)
        cab_y = (by0 + inset, by1 - inset)
        body.append(cabinet_block(cab_x, cab_y, (ground_top, cabinet_z_top)))
    body.append("    }")
    body.append("}")
    return "\n".join(body) + "\n"


def main():
    for task in sorted(TASKS):
        text = build(task)
        layout_dir = ROOT / "assets" / task / "layouts"
        layout_dir.mkdir(parents=True, exist_ok=True)
        path = layout_dir / f"{task}_scene_demo.usda"
        with open(path, "w", newline="\n", encoding="utf-8") as fh:
            fh.write(text)
        print(f"wrote {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
