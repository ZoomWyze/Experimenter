"""Read-only UV/material inventory. This is not a rendered appearance assessment."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from pxr import Usd, UsdGeom, UsdShade


def inventory(root):
    layouts = []
    for path in sorted((root / 'assets').glob('*/layouts/*_scene_layout.usda')):
        row = {'task': path.parents[1].name, 'layout': path.relative_to(root).as_posix()}
        try:
            stage = Usd.Stage.Open(str(path.resolve()))
            if stage is None:
                raise ValueError('stage could not be opened')
            meshes = [p for p in stage.Traverse() if p.IsA(UsdGeom.Mesh)]
            uv_meshes = [p for p in meshes if UsdGeom.PrimvarsAPI(p).GetPrimvar('st').HasValue()]
            row.update(meshes=len(meshes), meshes_with_uv=len(uv_meshes),
                       meshes_without_uv=len(meshes) - len(uv_meshes))
            row['uv_texture_nodes'] = sum(p.IsA(UsdShade.Shader) and
                                          UsdShade.Shader(p).GetIdAttr().Get() == 'UsdUVTexture'
                                          for p in stage.Traverse())
            row['roughness_texture_connections'] = sum(
                p.IsA(UsdShade.Shader) and bool(UsdShade.Shader(p).GetInput('roughness')) and
                UsdShade.Shader(p).GetInput('roughness').HasConnectedSource()
                for p in stage.Traverse())
            if not meshes:
                row['limitation'] = 'No composed Mesh: inspect sublayers and procedural primitives separately'
        except Exception as exc:
            row['error'] = str(exc)
        layouts.append(row)
    cad = [p.relative_to(root).as_posix() for p in (root / 'assets').rglob('*')
           if p.is_file() and p.suffix.lower() in {'.step', '.stp', '.iges', '.igs', '.obj', '.glb', '.gltf'}]
    return {'acceptance': 'CPU structure only; RTX not run', 'layouts': layouts,
            'texture_modules': [p.relative_to(root).as_posix() for p in
                                sorted((root / 'src/phybench/tasks').glob('*/textures.py'))],
            'cad_or_exchange_files': cad}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    result = inventory(args.root.resolve())
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'layouts': len(result['layouts']),
                      'errors': sum('error' in x for x in result['layouts']),
                      'texture_modules': len(result['texture_modules']),
                      'cad_or_exchange_files': len(result['cad_or_exchange_files'])}))


if __name__ == '__main__':
    main()
