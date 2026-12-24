#!/usr/bin/env python3
"""Export the procedural titration bench into versioned USD component files.

Any Python with ``pxr``, numpy and Pillow works, for example:

    PYTHONPATH=src uv run --with usd-core --with numpy --with pillow \
      python tools/assets/export_titration_assets.py

The live Studio scene builds the same geometry from ``phybench.tasks.titration.assets``;
these files make the assets inspectable in any USD viewer and pin them in review.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from pxr import Sdf, Usd, UsdGeom

from phybench.tasks.titration.assets import TitrationBench

COMPONENTS = {
    "environment": "build_environment",
    "retort_stand": "build_stand",
    "magnetic_stirrer": "build_stirrer",
    "beaker_250ml": "build_beaker",
    "burette_50ml": "build_burette",
    "ph_meter": "build_ph_meter",
    "ph_electrode": "build_electrode",
    "reagents": "build_reagents",
    "lighting": "build_lights",
}


def _new_stage(path: Path) -> Usd.Stage:
    stage = Usd.Stage.CreateNew(str(path))
    UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.z)
    UsdGeom.SetStageMetersPerUnit(stage, 1.0)
    return stage


def export(root: Path) -> dict:
    asset_dir = root / "assets" / "titration"
    source_dir = asset_dir / "source"
    texture_dir = asset_dir / "textures"
    layout_dir = asset_dir / "layouts"
    for directory in (source_dir, texture_dir, layout_dir):
        directory.mkdir(parents=True, exist_ok=True)
    report = {}
    for name, builder in COMPONENTS.items():
        path = source_dir / f"{name}.usda"
        stage = _new_stage(path)
        root_prim = UsdGeom.Xform.Define(stage, "/Titration")
        stage.SetDefaultPrim(root_prim.GetPrim())
        bench = TitrationBench(
            stage,
            "/Titration",
            texture_dir=texture_dir,
            texture_resolver=lambda texture: f"../textures/{Path(texture).name}",
            quality="pathtraced",
        )
        bench.m = bench._m()
        getattr(bench, builder)()
        stage.GetRootLayer().Save()
        meshes = sum(1 for prim in stage.Traverse() if prim.IsA(UsdGeom.Mesh))
        points = sum(len(UsdGeom.Mesh(prim).GetPointsAttr().Get() or []) for prim in stage.Traverse() if prim.IsA(UsdGeom.Mesh))
        report[name] = {"file": path.relative_to(root).as_posix(), "meshes": meshes, "points": points, "bytes": path.stat().st_size}
    # Remove textures from older generator versions.
    for texture in texture_dir.glob("*.png"):
        if not any(texture.name in (source_dir / f"{name}.usda").read_text() for name in COMPONENTS):
            texture.unlink()
    layout_path = layout_dir / "titration_scene_layout.usda"
    layout = Sdf.Layer.CreateNew(str(layout_path))
    layout.defaultPrim = "TitrationScene"
    stage = Usd.Stage.Open(layout)
    UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.z)
    UsdGeom.SetStageMetersPerUnit(stage, 1.0)
    scene = UsdGeom.Xform.Define(stage, "/TitrationScene")
    for name in COMPONENTS:
        prim = stage.DefinePrim(f"/TitrationScene/{''.join(part.title() for part in name.split('_'))}")
        prim.GetReferences().AddReference(f"../source/{name}.usda")
    scene.GetPrim().SetCustomDataByKey("phybench:dynamicState", "burette level, meniscus, solution colour, LCD digits, stir bar and drop are driven by isaac_scene.py")
    layout.Save()
    return report


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    args = parser.parse_args()
    report = export(args.root.resolve())
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
