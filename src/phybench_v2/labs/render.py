"""Shared USD host integration. Capture is supplied by the operator's renderer."""
from __future__ import annotations

import json
from pathlib import Path
import textwrap


def station_lines(record):
    """Small instrument face. Full public record is retained on the paginated console."""
    if not isinstance(record, dict):
        return ["RECORDED"]
    rows = []
    for row in record.get("readings") or ():
        if not isinstance(row, dict):
            continue
        key = row.get("instrument") or row.get("quantity")
        if not key:
            continue
        value = row.get("status") or row.get("value", record.get(key))
        if type(value) in (str, float, int):
            rows.append(f"{key}  {value} {row.get('unit', '')}".strip())
    if not rows:
        rows = [f"{key}  {v}" for key, v in record.items()
                if type(v) in (float, int, bool) and not key.endswith("_id")]
    return [line for line in rows if len(line) <= 44][:3] or ["RECORDED"]


def add_dial(bench, station, name, value):
    """Mount a physical pointer on the existing case using only the frozen public display."""
    from pxr import UsdGeom
    from ._render_assets import (
        DIAL_HEIGHT_M,
        DIAL_WIDTH_M,
        METERS,
        PIVOT_ABOVE_BOTTOM_M,
        needle_angle_deg,
        place as _at,
        quad,
        rounded_box,
    )

    x, y, z = station.x_m, station.y_m - station.depth_m / 2 - .028, .158
    root = "Pointer_" + name
    material = bench.materials.preview(root+"Scale", (1, 1, 1), roughness=.6, texture=name+"_dial")
    dark = bench.materials.preview(root+"Bezel", (.035, .043, .05), roughness=.4)
    red = bench.materials.preview(root+"Tip", (.8, .025, .02), roughness=.45)
    bench._mesh(root+"/Back", _at(rounded_box((DIAL_WIDTH_M + .014, .012, DIAL_HEIGHT_M + .014), .003), x, y+.007, z), dark)
    bench._mesh(root+"/Face", _at(quad(DIAL_WIDTH_M, DIAL_HEIGHT_M), x, y, z,
                                  rotations=(("x", 90.),)), material)
    pivot = UsdGeom.Xform.Define(bench.stage, bench.bench_path+"/"+root+"/Arm")
    pivot.AddTranslateOp().Set((x, y-.0015, z-DIAL_HEIGHT_M/2+PIVOT_ABOVE_BOTTOM_M))
    pivot.AddRotateYOp().Set(needle_angle_deg(value, METERS[name]["full_scale"]))
    for label, h, length, mat in (("Bar", .017, .044, dark), ("Tip", .044, .010, red)):
        mesh = rounded_box((.00075, .0006, length), .00015)
        bench._mesh(root+"/Arm/"+label, _at(mesh, 0, 0, h), mat)
    return (x, y, z)


def update_stations(bench, lab_id, displays, active):
    """Attach readouts to the session layer only, never to the archived USDC."""
    from ._render_assets import InstrumentFace
    from .shared_scene import get_shared_scene
    from .camera import face_center

    layout = get_shared_scene(lab_id)
    for st in layout.stations:
        name = st.instrument_id
        if name not in displays:
            continue
        for meter, field in (("voltmeter", "voltage_v"), ("ammeter", "current_a")):
            if name == "analog_"+meter and type(displays[name].get(field)) in (int, float):
                add_dial(bench, st, meter, displays[name][field])
        width = min(0.28, st.width_m * 0.88)
        center = face_center(st)
        title = ("LIVE " if name == active else "LAST ") + name.replace("_", " ").upper()
        InstrumentFace(bench, "Station_" + name, center, width, title,
                       station_lines(displays[name]), emissive=True)


def panel_pages(response):
    """Paginate the frozen public receipt without recomputing or rounding measurements."""
    payload = response.get("result", response)
    lines = []
    for line in json.dumps(payload, ensure_ascii=False, allow_nan=False, indent=1).splitlines():
        lines.extend(
            textwrap.wrap(
                line, width=46, replace_whitespace=False, drop_whitespace=False, break_on_hyphens=False
            )
        )
    return [lines[i : i + 5] for i in range(0, len(lines), 5)]


class SharedRenderer:
    """Capture the selected camera and physical readout pages on one composed USD stage.

    capture(stage, camera_path, output_png) must synchronously render a fresh PNG.
    Files from a failed call never acknowledge delivery.
    """

    def __init__(self, output, capture, *, motion_capture=None):
        self.output = Path(output)
        self.capture = capture
        self.motion_capture = motion_capture

    def __call__(self, scene_path, pose, response, tag):
        from pxr import Usd, UsdGeom, Gf
        from ._render_assets import ConsoleHost, InstrumentFace
        from PIL import Image
        from uuid import uuid4

        directory = self.output / (tag + "-" + uuid4().hex[:8])
        directory.mkdir(exist_ok=False, parents=True)
        stage = Usd.Stage.CreateInMemory()
        stage.GetRootLayer().subLayerPaths = [str(Path(scene_path).resolve())]
        if not stage.GetPrimAtPath("/World/Stations"):
            raise ValueError("missing shared geometry")

        def camera(name, eye, target, focal):
            path = "/World/Cameras/" + name
            lens = UsdGeom.Camera.Define(stage, path)
            matrix = Gf.Matrix4d().SetLookAt(Gf.Vec3d(*eye), Gf.Vec3d(*target), Gf.Vec3d(0, 0, 1))
            lens.AddTransformOp().Set(matrix.GetInverse())
            lens.CreateHorizontalApertureAttr(36.)
            lens.CreateFocalLengthAttr(focal)
            lens.CreateClippingRangeAttr(Gf.Vec2f(0.005, 50))
            return path

        response = dict(response)
        displays = response.pop("_stations", {})
        active = response.pop("_active", None)
        bench = ConsoleHost(stage, "/World/Console", texture_dir=directory.resolve())
        UsdGeom.Xformable(stage.GetPrimAtPath(bench.bench_path)).ClearXformOpOrder()
        if displays:
            update_stations(bench, Path(scene_path).stem, displays, active)
        from .patch_scene import compose
        controls = response.pop("_controls", (None, None))
        moving = bool(self.motion_capture and controls[0] and any(
            controls[0][k] != controls[1][k] for k in ("energized", "load_ohm")))
        compose(stage, Path(scene_path).stem, response.pop("_patch", {}), *controls, animate=moving)
        paths = []

        def render(view):
            path = directory / f"{len(paths):04d}.png"
            self.capture(stage, view, path)
            with Image.open(path) as image:
                if image.format != "PNG" or image.width < 640 or image.height < 360:
                    raise ValueError("bad frame dimensions")
                image.load()
                if all(lo == hi for lo, hi in image.convert("RGB").getextrema()):
                    raise ValueError("empty frame")
            paths.append(path)

        def step_waveform():
            """Render a public, normalized scope step response on the live display."""
            from ._render_assets import Image, ImageDraw, font
            import math

            image = Image.new("RGBA", (1200, 420), (9, 19, 31, 255))
            draw = ImageDraw.Draw(image)
            left, top, right, bottom = 82, 42, 1168, 358
            for i in range(7):
                x = left + (right - left) * i / 6
                draw.line((x, top, x, bottom), fill=(42, 63, 78, 255), width=2)
            for i in range(5):
                y = top + (bottom - top) * i / 4
                draw.line((left, y, right, y), fill=(42, 63, 78, 255), width=2)
            draw.line((left, (top + bottom) / 2, right, (top + bottom) / 2), fill=(93, 119, 132, 255), width=3)
            points = []
            for i in range(1001):
                x = left + (right - left) * i / 1000
                t = i / 1000
                # Normalized two-pole step response, shown as a qualitative instrument trace.
                response = 1.0 - (1.0 + 1.8 * t) * math.exp(-7.2 * t)
                y = (top + bottom) / 2 - response * (bottom - top) * .39
                points.append((x, y))
            draw.line(points, fill=(47, 230, 182, 255), width=6)
            face = font(30, bold=True)
            draw.text((left, 8), "STEP RESPONSE", font=face, fill=(215, 230, 239, 255))
            return image

        current = "/World/Cameras/Overview"
        wide = UsdGeom.Camera.Get(stage, current)
        wide.CreateHorizontalApertureAttr(36.)
        wide.CreateFocalLengthAttr(19.)
        if pose:
            current = camera("Inspection", pose["eye_m"], pose["target_m"], pose["focal_length_mm"])
        if moving:
            self.motion_capture(stage, current, directory, (0, 12, 24))
        render(current)
        if response.get("action") in ("acquire_step", "acquire_step_response", "step_response"):
            face = InstrumentFace(bench, "StepResponse", (-0.18, -0.86, 0.92), 0.96, "OSCILLOSCOPE  STEP", ["TRANSIENT CAPTURE", "OUTPUT TRACE"], emissive=True)
            face.set(["TRANSIENT CAPTURE", "OUTPUT TRACE"], image=step_waveform(), image_theme="dark")
            render(camera("StepResponse", (0.0, -2.45, 1.18), (-0.18, -0.86, 0.92), 42.0))
        if response.get("action") not in ("inspect_view", "inspect_station", "overview"):
            panel_view = camera("Readout", (0, -2.05, 0.92), (0, -0.86, 0.92), 31.0)
            pages = panel_pages(response)
            face = InstrumentFace(bench, "Display", (0, -0.86, 0.92), 0.72, "INSTRUMENT", ["READY"])
            for i, lines in enumerate(pages, 1):
                face.title = f"READOUT   {i} / {len(pages)}"
                face.signature = None
                face.set(lines)
                render(panel_view)
        return paths
