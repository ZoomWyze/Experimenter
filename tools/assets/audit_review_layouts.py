"""Audit composed USD assets, optionally adding missing review cameras and lights.

CPU structural inspection does not certify Isaac RTX appearance. Existing light
intensities and scientific geometry are deliberately preserved.
"""
from __future__ import annotations

import argparse
import importlib
import hashlib
import json
import os
import shutil
import tempfile
from pathlib import Path

from pxr import Gf, Sdf, Usd, UsdGeom, UsdLux

ROOT = Path(__file__).resolve().parents[2]


def build_missing(task, layout):
    module = importlib.import_module(f'phybench.tasks.{task}.assets')
    cls = getattr(module, ''.join(w.title() for w in task.split('_')) + 'Bench')
    textures = layout.parent.parent / 'textures'
    textures.mkdir(parents=True, exist_ok=True)
    stage = Usd.Stage.CreateInMemory()
    world = UsdGeom.Xform.Define(stage, '/World')
    stage.SetDefaultPrim(world.GetPrim())
    UsdGeom.SetStageMetersPerUnit(stage, 1.)
    UsdGeom.SetStageUpAxis(stage, 'Z')
    bench = cls(stage, '/World/Experiment', texture_dir=textures,
                texture_resolver=lambda p: '../textures/' + Path(p).name)
    bench.instrument_texture_dir = textures
    bench.instrument_texture_resolver = lambda p: '../textures/' + Path(p).name
    for source in getattr(bench, 'texture_files', {}).values():
        source = Path(source)
        dest = textures / source.name
        if source.is_file() and source.resolve() != dest.resolve():
            shutil.copyfile(source, dest)
    bench.build()
    # Some inherited builders keep a runtime texture cache. Make every PNG portable.
    for prim in stage.Traverse():
        for attr in prim.GetAttributes():
            value = attr.Get()
            if isinstance(value, Sdf.AssetPath) and value.path.lower().endswith('.png'):
                source = Path(value.resolvedPath or value.path)
                if source.is_file():
                    dest = textures / source.name
                    if source.resolve() != dest.resolve():
                        shutil.copyfile(source, dest)
                    attr.Set(Sdf.AssetPath('../textures/' + dest.name))
    stage.GetRootLayer().customLayerData = {
        'texture_runtime': 'CPU preview; Isaac regeneration required',
        'rtx_acceptance': 'not_run',
    }
    layout.parent.mkdir(parents=True, exist_ok=True)
    stage.GetRootLayer().Export(str(layout))


def build_registered_asset(task, layout):
    """Export the task's current procedural bench into its portable review folder."""
    module = importlib.import_module(f'phybench.tasks.{task}.assets')
    cls = getattr(module, ''.join(w.title() for w in task.split('_')) + 'Bench')
    textures = layout.parent.parent / 'textures'
    textures.mkdir(parents=True, exist_ok=True)
    stage = Usd.Stage.CreateInMemory()
    world = UsdGeom.Xform.Define(stage, '/World')
    stage.SetDefaultPrim(world.GetPrim())
    UsdGeom.SetStageMetersPerUnit(stage, 1.)
    UsdGeom.SetStageUpAxis(stage, 'Z')
    bench = cls(stage, '/World/Experiment', texture_dir=textures,
                texture_resolver=lambda p: '../textures/' + Path(p).name)
    bench.instrument_texture_dir = textures
    bench.instrument_texture_resolver = lambda p: '../textures/' + Path(p).name
    bench.build()
    for prim in stage.Traverse():
        for attr in prim.GetAttributes():
            value = attr.Get()
            if isinstance(value, Sdf.AssetPath) and value.path.lower().endswith('.png'):
                source = Path(value.resolvedPath or value.path)
                if source.is_file():
                    dest = textures / source.name
                    if source.resolve() != dest.resolve():
                        shutil.copyfile(source, dest)
                    attr.Set(Sdf.AssetPath('../textures/' + dest.name))
    layout.parent.mkdir(parents=True, exist_ok=True)
    stage.GetRootLayer().Export(str(layout))


def inspect(layout, repair=False):
    stage = Usd.Stage.Open(str(layout))
    if stage is None:
        raise RuntimeError(f'Cannot open {layout}')
    prims = list(stage.Traverse())
    geometry = [p for p in prims if p.IsA(UsdGeom.Gprim)]
    if not geometry:
        raise RuntimeError(f'No composed geometry: {layout}')
    if repair:
        if not stage.GetDefaultPrim():
            stage.SetDefaultPrim(stage.GetPrimAtPath('/World'))
        root = str(stage.GetDefaultPrim().GetPath()) + '/Review'
        if not any(p.IsA(UsdLux.DomeLight) for p in prims):
            UsdLux.DomeLight.Define(stage, root + '/Environment').CreateIntensityAttr(700.)
        if not any(p.IsA(UsdLux.RectLight) or p.IsA(UsdLux.SphereLight) or
                   p.IsA(UsdLux.DistantLight) for p in prims):
            light = UsdLux.RectLight.Define(stage, root + '/Softbox')
            light.CreateIntensityAttr(1200.)
            light.CreateWidthAttr(1.5)
            light.CreateHeightAttr(1.)
            UsdGeom.Xformable(light).AddTranslateOp().Set(Gf.Vec3d(0, 0, 2.5))
        if not any(p.IsA(UsdGeom.Camera) for p in prims):
            cache = UsdGeom.BBoxCache(Usd.TimeCode.Default(), ['default', 'render'])
            bounds = cache.ComputeWorldBound(stage.GetDefaultPrim()).ComputeAlignedRange()
            center = bounds.GetMidpoint()
            radius = max(bounds.GetSize().GetLength() / 2, .3)
            eye = center + Gf.Vec3d(0, -2.8 * radius, 1.8 * radius)
            camera = UsdGeom.Camera.Define(stage, root + '/Overview')
            camera.CreateFocalLengthAttr(24.)
            camera.CreateClippingRangeAttr(Gf.Vec2f(.01, 1000.))
            camera.AddTransformOp().Set(Gf.Matrix4d().SetLookAt(
                eye, center, Gf.Vec3d(0, 0, 1)).GetInverse())
        stage.GetRootLayer().Save()
    stage = Usd.Stage.Open(str(layout))
    prims = list(stage.Traverse())
    missing = []
    for p in prims:
        for attr in p.GetAttributes():
            value = attr.Get()
            if isinstance(value, Sdf.AssetPath) and value.path.lower().endswith('.png') and not value.resolvedPath:
                missing.append(value.path)
    result = dict(task=layout.parent.parent.name, default_prim=str(stage.GetDefaultPrim().GetPath()),
                  geometry=sum(p.IsA(UsdGeom.Gprim) for p in prims),
                  cameras=sum(p.IsA(UsdGeom.Camera) for p in prims),
                  dome_lights=sum(p.IsA(UsdLux.DomeLight) for p in prims),
                  composition_errors=[str(e) for e in stage.GetCompositionErrors()],
                  missing_textures=sorted(set(missing)), rtx_acceptance='not_run')
    if not stage.GetDefaultPrim() or result['composition_errors'] or missing:
        raise RuntimeError(result)
    return result


def refresh_manifest_hashes():
    """Keep existing export inventories consistent without claiming RTX acceptance."""
    for manifest in (ROOT / 'assets').rglob('*manifest.json'):
        data = json.loads(manifest.read_text(encoding='utf-8'))
        # Some exporters store an array of records rather than a file inventory.
        if not isinstance(data, dict) or not isinstance(data.get('files'), dict):
            continue
        folder = manifest.parent.parent if manifest.parent.name == 'generated' else manifest.parent
        changed = False
        for name, digest in data.get('files', {}).items():
            path = folder / name.replace('\\', '/')
            if path.is_file() and isinstance(digest, str):
                actual = hashlib.sha256(path.read_bytes()).hexdigest()
                if actual != digest:
                    data['files'][name] = actual
                    changed = True
        if changed:
            manifest.write_text(json.dumps(data, indent=2) + '\n', encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repair', action='store_true')
    parser.add_argument('--tasks', nargs='*', help='Limit audit to selected task IDs')
    parser.add_argument('--repair-placeholders', action='store_true',
                        help='Re-export selected registered placeholder layouts from their current asset builders')
    args = parser.parse_args()
    if args.repair:
        repair_tasks = ('michelson_refractivity_identification', 'calorimeter_fault_diagnosis', 'conductometric_kinetics')
        if args.tasks:
            repair_tasks = tuple(task for task in repair_tasks if task in args.tasks)
        for task in repair_tasks:
            layout = ROOT / 'assets' / task / 'layouts' / f'{task}_scene_layout.usda'
            if (not layout.exists() or 'placeholder layout' in layout.read_text(encoding='utf-8')
                    or 'CPU preview; Isaac regeneration required' in layout.read_text(encoding='utf-8')):
                build_missing(task, layout)
    if args.repair_placeholders:
        if not args.tasks:
            raise SystemExit('--repair-placeholders requires explicit --tasks to keep asset changes scoped')
        for task in args.tasks:
            layout = ROOT / 'assets' / task / 'layouts' / f'{task}_scene_layout.usda'
            build_registered_asset(task, layout)
    layouts = sorted((ROOT / 'assets').glob('*/layouts/*_scene_layout.usda'))
    if args.tasks:
        wanted = set(args.tasks)
        layouts = [p for p in layouts if p.parent.parent.name in wanted]
        found = {p.parent.parent.name for p in layouts}
        missing = wanted - found
        if missing:
            raise SystemExit(f'No review layout found for: {", ".join(sorted(missing))}')
    results = [inspect(p, args.repair) for p in layouts]
    if os.environ.get('PHYBENCH_ASSET_AUDIT_ALL_REGISTERED') == '1':
        from phybench.tasks import BUILTIN_TASKS
        registered = set(BUILTIN_TASKS.ids())
        absent = registered - {p.parent.parent.name for p in layouts}
        if absent:
            raise SystemExit(f'Registered tasks missing review layouts: {", ".join(sorted(absent))}')
    if args.repair:
        refresh_manifest_hashes()
    report = ROOT / 'assets' / 'review-layout-audit.json'
    report.write_text(json.dumps(results, indent=2) + '\n', encoding='utf-8')
    print(f'{len(results)} composed layouts checked; report: {report}')


if __name__ == '__main__':
    main()
