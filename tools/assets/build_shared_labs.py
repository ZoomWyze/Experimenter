"""Build portable Z-up USD benches from selected geometry of registered instruments."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import tempfile

from pxr import Gf, Sdf, Usd, UsdGeom, UsdLux
from phybench_v2.labs.atomic_assets import get_atomic_asset_spec
from phybench_v2.labs.shared_scene import SHARED_LAB_SCENES
from phybench_v2.labs.camera import inspect_station
from tools.assets.export_procedural_scene import build


def selected(stage, spec):
    for prim in stage.Traverse():
        if not prim.IsA(UsdGeom.Gprim):
            continue
        path = str(prim.GetPath()).split("/")[4:]
        name = "/".join(path).lower()
        if (
            any(k.lower() in name for k in spec.include_substrings)
            and not any(k.lower() in name for k in spec.exclude_substrings)
            and UsdGeom.Imageable(prim).ComputeVisibility() != "invisible"
        ):
            yield prim


def camera(stage, name, eye, target, focal=28.0):
    cam = UsdGeom.Camera.Define(stage, "/World/Cameras/" + name)
    cam.AddTransformOp().Set(
        Gf.Matrix4d().SetLookAt(Gf.Vec3d(*eye), Gf.Vec3d(*target), Gf.Vec3d(0, 0, 1)).GetInverse()
    )
    cam.CreateHorizontalApertureAttr(36.)
    cam.CreateFocalLengthAttr(19. if name == "Overview" else focal)
    cam.CreateClippingRangeAttr(Gf.Vec2f(0.005, 50))


def assemble(lab_id, out):
    layout = SHARED_LAB_SCENES[lab_id]
    if layout.validate_geometry():
        raise ValueError(layout.validate_geometry())
    stage = Usd.Stage.CreateInMemory()
    stage.SetDefaultPrim(UsdGeom.Xform.Define(stage, "/World").GetPrim())
    UsdGeom.SetStageUpAxis(stage, "Z")
    UsdGeom.SetStageMetersPerUnit(stage, 1.0)
    desk = UsdGeom.Cube.Define(stage, "/World/Desk")
    desk.CreateSizeAttr(1.0)
    desk.AddTranslateOp().Set((0, 0, -0.04))
    desk.AddScaleOp().Set((layout.bench_width_m, layout.bench_depth_m, 0.08))
    desk.CreateDisplayColorAttr([(0.34, 0.38, 0.41)])
    # A restrained room shell gives the instruments scale cues and keeps the
    # overview camera from looking into an empty void.  Keep the work surface
    # clear so station geometry and leads remain easy to inspect.
    floor = UsdGeom.Cube.Define(stage, "/World/Environment/Floor")
    floor.CreateSizeAttr(1.0)
    floor.AddTranslateOp().Set((0, 0, -0.82))
    floor.AddScaleOp().Set((layout.bench_width_m + 1.2, layout.bench_depth_m + 1.8, 0.06))
    floor.CreateDisplayColorAttr([(0.20, 0.24, 0.27)])

    def room_box(path, center, size, color):
        obj = UsdGeom.Cube.Define(stage, path)
        obj.CreateSizeAttr(1.0)
        obj.AddTranslateOp().Set(center)
        obj.AddScaleOp().Set(size)
        obj.CreateDisplayColorAttr([color])

    room_box("/World/Environment/Backsplash", (0, layout.bench_depth_m / 2 + 0.035, 0.22),
             (layout.bench_width_m + 0.3, 0.07, 0.48), (0.72, 0.76, 0.75))
    leg_x = layout.bench_width_m / 2 - 0.11
    leg_y = layout.bench_depth_m / 2 - 0.11
    for ix, x in enumerate((-leg_x, leg_x)):
        for iy, y in enumerate((-leg_y, leg_y)):
            room_box(f"/World/Desk/Leg_{ix}_{iy}", (x, y, -0.40), (0.075, 0.075, 0.72),
                     (0.12, 0.16, 0.19))
    # A shallow rear cable raceway is outside the instrument footprint.
    room_box("/World/Environment/CableRaceway",
             (0, layout.bench_depth_m / 2 - 0.055, 0.025),
             (layout.bench_width_m - 0.16, 0.055, 0.045), (0.11, 0.15, 0.17))
    key = UsdLux.DomeLight.Define(stage, "/World/Light")
    key.CreateIntensityAttr(450.0)
    fill = UsdLux.RectLight.Define(stage, "/World/Environment/BenchSoftbox")
    fill.CreateIntensityAttr(850.0)
    fill.CreateWidthAttr(layout.bench_width_m * 0.75)
    fill.CreateHeightAttr(1.1)
    fill.AddTranslateOp().Set((0, -0.25, 2.6))
    camera(stage, "Overview", layout.overview_camera_pos_m, layout.overview_camera_target_m)
    manifest = {}
    cache = {}
    errors = []
    for slot in layout.stations:
        key = slot.instrument_id
        spec = get_atomic_asset_spec(lab_id, key)
        task = spec.source_task_id
        if task not in cache:
            cache[task] = build(task)[0]
        source = cache[task]
        geometry = list(selected(source, spec))
        if not geometry:
            errors.append(key)
            print("EMPTY", task, key, flush=True)
            continue
        bounds = Gf.Range3d()
        bbox = UsdGeom.BBoxCache(Usd.TimeCode.Default(), ["default", "render", "proxy"])
        for prim in geometry:
            bounds.UnionWith(bbox.ComputeWorldBound(prim).ComputeAlignedRange())
        size = bounds.GetSize()
        if bounds.IsEmpty() or max(size) <= 0:
            raise ValueError("no geometry for " + key)
        factor = 0.94 * min(
            limit / extent
            for limit, extent in zip((slot.width_m, slot.depth_m, slot.height_m), size)
            if extent > 0
        )
        center = bounds.GetMidpoint()
        path = "/World/Stations/" + key
        root = UsdGeom.Xform.Define(stage, path)
        root.AddTranslateOp().Set((slot.x_m, slot.y_m, 0.001))
        root.AddScaleOp().Set((factor, factor, factor))
        root.AddTranslateOp(opSuffix="center").Set((-center[0], -center[1], -bounds.GetMin()[2]))
        originals = []
        for i, prim in enumerate(geometry):
            dest = path + "/part_" + str(i)
            if not Sdf.CopySpec(
                source.GetRootLayer(), prim.GetPath(), stage.GetRootLayer(), Sdf.Path(dest)
            ):
                raise ValueError("USD copy failed")
            part = stage.GetPrimAtPath(dest)
            for child in list(part.GetChildren()):
                stage.RemovePrim(child.GetPath())
            xf = UsdGeom.Xformable(part)
            xf.MakeMatrixXform().Set(
                UsdGeom.Xformable(prim).ComputeLocalToWorldTransform(Usd.TimeCode.Default())
            )
            # Baked display colours keep the assembly independent of machine-local texture caches.
            for rel in part.GetRelationships():
                if rel.GetName().startswith("material:binding"):
                    part.RemoveProperty(rel.GetName())
            originals.append(str(prim.GetPath()))
        pose = inspect_station(lab_id, key)
        camera(stage, key, pose.eye_m, pose.target_m, pose.focal_length_mm)
        manifest[key] = {"task": task, "paths": originals, "scale": factor}
        print(lab_id, key, len(geometry), flush=True)
    if errors:
        raise ValueError("unresolved stations " + str(errors))
    out.mkdir(parents=True, exist_ok=True)
    dest = out / (lab_id + ".usdc")
    if not stage.GetRootLayer().Export(str(dest)):
        raise OSError(dest)
    reopened = Usd.Stage.Open(str(dest))
    if not reopened or len(reopened.GetPrimAtPath("/World/Stations").GetChildren()) != len(
        layout.stations
    ):
        raise ValueError("assembly failed readback")
    (out / (lab_id + ".json")).write_text(json.dumps(manifest, indent=2), encoding="utf-8")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("output", type=Path)
    p.add_argument("--lab", choices=SHARED_LAB_SCENES)
    args = p.parse_args()
    failures = []
    args.output.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=args.output) as temp:
        os.environ["PHYBENCH_STUDIO_CAPTURE_ROOT"] = os.path.relpath(temp)
        for lab in [args.lab] if args.lab else SHARED_LAB_SCENES:
            try:
                assemble(lab, args.output.resolve())
            except Exception as exc:
                import traceback

                traceback.print_exc()
                failures.append(lab)
    if failures:
        raise SystemExit("failed: " + ", ".join(failures))
