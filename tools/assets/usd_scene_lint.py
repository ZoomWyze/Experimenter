"""Composition-aware USD acceptance checks adapted from usd-scene-lint.

The benchmark uses scientific models to drive observations. Absence of a rigid
body is reported, never 'repaired' by enabling an unrelated physics simulation.
CPU checks do not certify RTX appearance or scientific contact dynamics.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from pxr import Sdf, Usd, UsdGeom, UsdPhysics, UsdShade, UsdUtils

ROOT = Path(__file__).resolve().parents[2]
RUNTIME_MDL_MODULES = {'OmniGlass.mdl'}


def inspect(path: Path, *, expected_root: str = '/World') -> dict:
    result = dict(file=path.relative_to(ROOT).as_posix() if path.is_relative_to(ROOT) else str(path),
                  findings=[], statistics={}, rtx_acceptance='not_run')

    def issue(severity, code, prim, message):
        result['findings'].append(dict(severity=severity, code=code, prim=str(prim), message=message))

    try:
        stage = Usd.Stage.Open(str(path.resolve()))
        if stage is None:
            raise ValueError('OpenUSD returned no stage')
    except Exception as exc:
        issue('ERROR', 'USD_OPEN', '/', str(exc))
        return result
    for error in stage.GetCompositionErrors():
        issue('ERROR', 'COMPOSITION', '/', str(error))
    if not stage.GetDefaultPrim():
        issue('ERROR', 'DEFAULT_PRIM', '/', 'Missing defaultPrim')
    if UsdGeom.GetStageMetersPerUnit(stage) != 1:
        issue('ERROR', 'UNITS', '/', 'Project requires metersPerUnit=1')
    if UsdGeom.GetStageUpAxis(stage) != 'Z':
        issue('ERROR', 'UP_AXIS', '/', 'Isaac Sim project requires Z up')
    if not stage.GetPrimAtPath(expected_root):
        issue('ERROR', 'WORLD_ROOT', '/', f'Missing {expected_root}')
    try:
        layers, assets, unresolved = UsdUtils.ComputeAllDependencies(str(path.resolve()))
        for dependency in unresolved:
            if dependency in RUNTIME_MDL_MODULES:
                issue('WARN', 'RUNTIME_MDL_UNVERIFIED', '/', dependency+' is resolved by Isaac MDL search paths; verify in RTX runtime')
            else:
                issue('ERROR', 'MISSING_DEPENDENCY', '/', dependency)
    except Exception as exc:
        issue('ERROR', 'DEPENDENCY_CHECK', '/', str(exc))
        layers, assets = [], []
    prims = list(stage.Traverse())
    cache = UsdGeom.BBoxCache(Usd.TimeCode.Default(), ['default', 'render'])
    triangles = meshes = materials = rigid_bodies = colliders = 0
    texture_files = set()
    cube_bounds = {}
    for prim in prims:
        p = prim.GetPath()
        if prim.IsA(UsdGeom.Mesh):
            meshes += 1
            mesh = UsdGeom.Mesh(prim)
            counts = mesh.GetFaceVertexCountsAttr().Get() or []
            indices = mesh.GetFaceVertexIndicesAttr().Get() or []
            points = mesh.GetPointsAttr().Get() or []
            triangles += sum(max(0, int(n)-2) for n in counts)
            if sum(counts) != len(indices) or any(i < 0 or i >= len(points) for i in indices):
                issue('ERROR', 'MESH_TOPOLOGY', p, 'Invalid face counts or vertex indices')
            if any(not math.isfinite(float(v)) for point in points for v in point):
                issue('ERROR', 'NONFINITE_POINTS', p, 'Mesh contains NaN or infinity')
        if prim.IsA(UsdGeom.Gprim):
            imageable = UsdGeom.Imageable(prim)
            if imageable.ComputeVisibility() != UsdGeom.Tokens.invisible:
                material, _ = UsdShade.MaterialBindingAPI(prim).ComputeBoundMaterial()
                if not material:
                    issue('WARN', 'MATERIAL_UNBOUND', p, 'Visible geometry has no bound material')
            extent = UsdGeom.Boundable(prim).GetExtentAttr().Get()
            if extent is not None and (len(extent) != 2 or any(len(v) != 3 for v in extent)):
                issue('ERROR', 'EXTENT_SCHEMA', p, 'Extent must contain two vec3 bounds')
        if prim.IsA(UsdGeom.Cube):
            # Compute transformed geometry, independently of authored extent.
            cube = UsdGeom.Cube(prim)
            size = float(cube.GetSizeAttr().Get())
            if not math.isfinite(size) or size <= 0:
                issue('ERROR', 'CUBE_SIZE', p, 'Cube size must be finite and positive')
            bounds = cache.ComputeWorldBound(prim).ComputeAlignedRange()
            cube_bounds[str(p)] = [list(bounds.GetMin()), list(bounds.GetMax())]
        if prim.IsA(UsdShade.Material):
            materials += 1
        if prim.HasAPI(UsdPhysics.RigidBodyAPI):
            rigid_bodies += 1
            if not prim.HasAPI(UsdPhysics.MassAPI):
                issue('WARN', 'MASS_IMPLICIT', p, 'Rigid body has no explicit mass/density')
            parent = prim.GetParent()
            while parent:
                if parent.HasAPI(UsdPhysics.RigidBodyAPI):
                    issue('ERROR', 'NESTED_RIGID_BODY', p, 'Rigid body has a rigid-body ancestor')
                    break
                parent = parent.GetParent()
        if prim.HasAPI(UsdPhysics.CollisionAPI):
            colliders += 1
        xf = UsdGeom.Xformable(prim)
        if xf:
            matrix = xf.ComputeLocalToWorldTransform(Usd.TimeCode.Default())
            if any(not math.isfinite(float(v)) for row in matrix for v in row):
                issue('ERROR', 'NONFINITE_TRANSFORM', p, 'Transform contains NaN or infinity')
            elif matrix.GetDeterminant() <= 0:
                issue('WARN', 'MIRRORED_OR_SINGULAR', p, 'Negative or zero transform determinant')
        for attr in prim.GetAttributes():
            value = attr.Get()
            values = [value] if isinstance(value, Sdf.AssetPath) else (
                list(value) if attr.GetTypeName() == Sdf.ValueTypeNames.AssetArray and value is not None else [])
            for asset in values:
                if not asset.path:
                    continue
                if Path(asset.path).is_absolute() or ':/' in asset.path.replace('\\', '/'):
                    issue('ERROR', 'NONPORTABLE_ASSET', p, asset.path)
                if not asset.resolvedPath:
                    if asset.path in RUNTIME_MDL_MODULES:
                        issue('WARN', 'RUNTIME_MDL_UNVERIFIED', p, asset.path+' requires Isaac MDL runtime')
                    else:
                        issue('ERROR', 'MISSING_ASSET', p, asset.path)
                elif Path(asset.resolvedPath).suffix.lower() in ('.png', '.jpg', '.jpeg', '.exr', '.hdr'):
                    texture_files.add(asset.resolvedPath)
            for target in attr.GetConnections():
                if not stage.GetPropertyAtPath(target):
                    issue('ERROR', 'DANGLING_CONNECTION', p, str(target))
        for relationship in prim.GetRelationships():
            if relationship.GetName().startswith('material:binding'):
                for target in relationship.GetTargets():
                    if not stage.GetPrimAtPath(target):
                        issue('ERROR', 'DANGLING_MATERIAL', p, str(target))
    if rigid_bodies == 0:
        issue('INFO', 'MODEL_DRIVEN_SCENE', '/', 'No rigid bodies; scientific model drives observations. No dynamics certification.')
    for root in ('/World/Backdrop',):
        ground = cube_bounds.get(root+'/Ground')
        wall = cube_bounds.get(root+'/BackWall')
        cabinet_prim = stage.GetPrimAtPath(root+'/BenchCabinet')
        cabinet = None
        if cabinet_prim:
            bounds = UsdGeom.BBoxCache(Usd.TimeCode.Default(), ['default']).ComputeWorldBound(cabinet_prim).ComputeAlignedRange()
            cabinet = (list(bounds.GetMin()), list(bounds.GetMax()))
            cube_bounds[root+'/BenchCabinet'] = cabinet
        if ground and wall and abs(ground[1][2]-wall[0][2]) > .001:
            issue('ERROR', 'WALL_GROUND_GAP', root+'/BackWall', 'Wall does not rest on ground')
        if cabinet and ground and abs(cabinet[0][2]-ground[1][2]) > .001:
            issue('ERROR', 'CABINET_GROUND_GAP', root+'/BenchCabinet', 'Cabinet does not rest on ground')
    result['statistics'] = dict(prims=len(prims), meshes=meshes, triangles=triangles,
        materials=materials, max_depth=max((str(p.GetPath()).count('/') for p in prims), default=0),
        instances=sum(p.IsInstance() for p in prims), rigid_bodies=rigid_bodies, colliders=colliders,
        texture_count=len(texture_files), texture_bytes=sum(Path(p).stat().st_size for p in texture_files),
        dependency_layers=len(layers), dependency_assets=len(assets))
    result['backdrop_world_bounds'] = {k: v for k, v in cube_bounds.items() if '/Backdrop/' in k}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--include-legacy-demos', action='store_true',
                        help='Also inspect the historical collision/friction demo layers')
    args = parser.parse_args()
    layouts = sorted((ROOT/'assets').glob('*/layouts/*_scene_layout.usda'))
    demos = sorted((ROOT/'assets').glob('*/layouts/*_scene_demo.usda'))
    if not args.include_legacy_demos:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from generate_demo_overlays import TASKS
        selected = set(TASKS) | {'protein_working_solution_prep', 'recrystallization_prep'}
        demos = [p for p in demos if p.parent.parent.name in selected]
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(inspect, layouts + demos))
    totals = {s: sum(f['severity'] == s for r in results for f in r['findings']) for s in ('ERROR','WARN','INFO')}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(dict(summary=dict(files=len(results), **totals), results=results), indent=2), encoding='utf-8')
    print(json.dumps(dict(files=len(results), **totals)))
    return int(totals['ERROR'] > 0)


if __name__ == '__main__':
    raise SystemExit(main())
