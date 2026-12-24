"""Stamp and audit the existing calibrated gravity assets without altering geometry."""
from pathlib import Path
import hashlib
import json
from pxr import Usd, UsdGeom

ROOT = Path(__file__).resolve().parents[2]


def main():
    base = ROOT / 'assets/gravity'
    audit = []
    for path in sorted(base.rglob('*.usda')):
        stage = Usd.Stage.Open(str(path))
        if not stage:
            raise RuntimeError(f'Cannot open {path}')
        def apparatus_snapshot(scene):
            return [(str(prim.GetPath()), prim.GetTypeName(),
                     [(a.GetName(), str(a.Get())) for a in prim.GetAttributes()])
                    for prim in scene.Traverse()]
        before = apparatus_snapshot(stage)
        # Apparatus coordinates are authored in the same Z-up convention as the layouts.
        UsdGeom.SetStageUpAxis(stage, 'Z')
        layer = stage.GetRootLayer()
        data = dict(layer.customLayerData)
        if 'rtx_acceptance' in data and 'historical_rtx_acceptance' not in data:
            data['historical_rtx_acceptance'] = data['rtx_acceptance']
        data.update(task_id='gravity', task_version='4.0',
                    rtx_acceptance='not_run_for_4.0',
                    asset_role='calibrated apparatus; no hidden scientific condition',
                    contract_document='docs/gravity-evidence-v4.md')
        layer.customLayerData = data
        layer.Save()
        path.write_text(path.read_text(encoding='utf-8').rstrip()+'\n', encoding='utf-8')
        reopened = Usd.Stage.Open(str(path))
        assert reopened.GetRootLayer().customLayerData['task_version'] == '4.0'
        assert before == apparatus_snapshot(reopened), 'Apparatus properties changed'
        audit.append({'path': path.relative_to(base).as_posix(),
                      'prims': len(list(reopened.Traverse())),
                      'geometry_prims': sum(p.IsA(UsdGeom.Gprim) for p in reopened.Traverse()),
                      'cameras': [str(p.GetPath()) for p in reopened.Traverse() if p.IsA(UsdGeom.Camera)],
                      'meters_per_unit': UsdGeom.GetStageMetersPerUnit(reopened),
                      'up_axis': str(UsdGeom.GetStageUpAxis(reopened))})
    assert len(audit) == 8, 'Expected two layouts and six apparatus source layers'
    assert all(x['meters_per_unit'] == 1 and x['up_axis'] == 'Z' for x in audit)
    def digest(path):
        return hashlib.sha256(path.read_bytes()).hexdigest()
    manifest = {
        'task': 'gravity', 'task_version': '4.0', 'asset_layer_version': '4.0',
        'constant_g_relative_tolerance': .02, 'audit_runtime': 'CPU OpenUSD; no RTX rendering',
        'evaluation_protocol': 'scientific-outcome-v1',
        'condition_protocol': 'baseline-observation-structure-v1',
        'geometry_policy': 'preserve calibrated geometry; update layer metadata only',
        'rtx_acceptance': 'not_run_for_4.0',
        'real_model_evaluation': 'not_run_for_4.0',
        'local_structure_audit': {'usd_stages': len(audit), 'stages': audit, 'failures': []},
        'files_sha256': {p.relative_to(base).as_posix(): digest(p)
                         for p in sorted(base.rglob('*')) if p.is_file() and
                         p.name != 'outcome-pilot-manifest.json'},
        'contract_sources_sha256': {p.relative_to(ROOT).as_posix(): digest(p)
             for p in sorted((ROOT/'src/phybench/tasks/gravity').rglob('*')) if p.is_file() and '__pycache__' not in p.parts and p.suffix in ('.py', '.json', '.md')},
    }
    (base/'outcome-pilot-manifest.json').write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False)+'\n', encoding='utf-8')
    print(json.dumps({'usd_stages': len(audit), 'failures': []}))


if __name__ == '__main__':
    main()
