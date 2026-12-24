"""Export the initial Studio apparatus, shared room and portable texture assets.

Run from the repository root with python -m tools.assets.export_lab_review OUT.
Never pass a formal run directory as OUT. This generates review assets only.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import tempfile

from pxr import Gf, Sdf, Usd, UsdGeom

from phybench.labkit.laboratory import build_workbench
from phybench.labkit.overview import apparatus_points, fit_overview, overview_optics, style_apparatus
from phybench.tasks import BUILTIN_TASKS
from tools.assets.export_procedural_scene import build
from tools.evaluation.formal_tasks import formal_task_ids


def package_textures(stage, root):
    """Localise generated textures, leaving Isaac's OmniGlass MDL as a renderer dependency."""
    cache = {}
    for prim in stage.Traverse():
        for attr in prim.GetAuthoredAttributes():
            if attr.GetTypeName() != Sdf.ValueTypeNames.Asset:
                continue
            asset = attr.Get()
            if not asset or not asset.path or asset.path == "OmniGlass.mdl":
                continue
            source = Path(asset.resolvedPath or asset.path)
            if source not in cache:
                if source.suffix.lower() not in {".png", ".jpg", ".jpeg", ".exr", ".tif", ".tiff"}:
                    raise ValueError(f"Unexpected dependency at {attr.GetPath()}")
                data = source.read_bytes()
                filename = hashlib.sha256(data).hexdigest() + source.suffix.lower()
                dest = root / "textures" / filename
                dest.parent.mkdir(exist_ok=True)
                if not dest.exists():
                    dest.write_bytes(data)
                cache[source] = "./textures/" + filename
            attr.Set(Sdf.AssetPath(cache[source]))
    return len(set(cache.values()))


def export(task, root):
    stage, _, scene = build(task)
    task_root = "/World/Experiments/" + task
    style_apparatus(stage, task_root)
    eye, target = fit_overview(apparatus_points(stage, task_root))
    camera = UsdGeom.Camera.Get(stage, "/World/OverviewCamera")
    overview_optics(camera)
    matrix = Gf.Matrix4d().SetLookAt(Gf.Vec3d(*eye), Gf.Vec3d(*target), Gf.Vec3d(0,0,1))
    camera.GetOrderedXformOps()[0].Set(matrix.GetInverse())
    if getattr(scene, "uses_default_room", True):
        build_workbench(stage)
    textures = package_textures(stage, root)
    layer = stage.GetRootLayer()
    version = BUILTIN_TASKS.get(task).metadata["version"]
    layer.customLayerData = dict(layer.customLayerData, task_id=task, task_version=version,
                                 asset_role="Initial scene for review", rtx_acceptance="not_run")
    path = root / (task + ".usdc")
    if not layer.Export(str(path)):
        raise RuntimeError(f"Export failed for {task}")
    reopened = Usd.Stage.Open(str(path))
    if reopened.GetCompositionErrors() or not reopened.GetPrimAtPath("/World/OverviewCamera"):
        raise ValueError(f"Composition or camera error in {task}")
    bounds = {}
    cache = UsdGeom.BBoxCache(Usd.TimeCode.Default(), ["default", "render"])
    for prim in reopened.Traverse():
        for attr in prim.GetAuthoredAttributes():
            if attr.GetTypeName() == Sdf.ValueTypeNames.Asset:
                asset = attr.Get()
                if asset and asset.path and asset.path != "OmniGlass.mdl" and not asset.resolvedPath:
                    raise ValueError(f"Missing texture at {attr.GetPath()}")
        if not prim.IsA(UsdGeom.Gprim) or prim.GetPath().HasPrefix("/World/Room"):
            continue
        box = cache.ComputeWorldBound(prim).ComputeAlignedRange()
        if not box.IsEmpty():
            bounds[str(prim.GetPath())] = [round(v*1000, 2) for v in (*box.GetMin(), *box.GetMax())]
    if not bounds:
        raise RuntimeError(f"Empty scene for {task}")
    (root / "bounds_mm").mkdir(exist_ok=True)
    (root / "bounds_mm" / (task + ".json")).write_text(
        json.dumps(bounds, allow_nan=False), encoding="utf-8")
    return {"task": task, "version": version, "geometry": len(bounds), "textures": textures}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("tasks", nargs="*")
    args = parser.parse_args()
    root = args.directory.resolve()
    root.mkdir(exist_ok=True, parents=True)
    ids = formal_task_ids()
    if set(args.tasks) - set(ids):
        parser.error("Unknown or non-formal task")
    with tempfile.TemporaryDirectory() as tmp:
        os.environ["PHYBENCH_STUDIO_CAPTURE_ROOT"] = str(Path(tmp) / "captures")
        for task in args.tasks or ids:
            print(json.dumps(export(task, root)), flush=True)


if __name__ == "__main__":
    main()
