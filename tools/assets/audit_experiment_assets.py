"""审查全部注册实验的资产与中文开发文档。

本工具只执行 CPU/OpenUSD 检查；RTX、遮挡与半分度可读性保留为未验收。
"""
from __future__ import annotations

import argparse
import ast
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import importlib.util
import json
from pathlib import Path
import re

from PIL import Image
from pxr import Sdf, Usd, UsdGeom, UsdUtils

from phybench.tasks import BUILTIN_TASKS

ROOT = Path(__file__).resolve().parents[2]
SECTIONS = ('类型', '科学问题', '仪器与工具', '视角', '题面', '难度', '通过要求', '可比性说明')
LEGACY_SECTIONS = ('类型', '科学问题', '仪器与工具', '视角', '关键读数', '难度', '评分', '硬门槛', '可比性说明')
ASSET_SECTIONS = ('资产清单', '生成与运行', '视角与读数', '重建与验证', '验收状态')


def relative(path):
    return path.relative_to(ROOT).as_posix()


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def task_section(card, name):
    match = re.search(r'^#+\s*(?:\d+[.、 ]\s*)?' + re.escape(name)
                      + r'[^\n]*\n(.*?)(?=^#+|\Z)', card, re.M | re.S)
    return match[1] if match else ''


def document(path):
    if not path.is_file():
        return dict(path=relative(path), exists=False, findings=['说明文档缺失'])
    content = path.read_text(encoding='utf-8-sig')
    prose = re.sub(r'```.*?```|`[^`]+`|https?://\S+', '', content, flags=re.S)
    han = len(re.findall(r'[\u4e00-\u9fff]', prose))
    # Flag complete English prose lines; identifiers and citations are allowed.
    english = [line.strip() for line in prose.splitlines()
               if len(re.findall(r'\b[A-Za-z]{2,}\b', line)) >= 7
               and not re.search(r'[\u4e00-\u9fff]', line)]
    links = []
    for target in re.findall(r'\]\(([^)]+)\)', content):
        target = target.strip('<>').split('#', 1)[0]
        if not target or re.match(r'\w+://', target):
            continue
        target = target.split(' "', 1)[0]
        if not (path.parent / target).exists():
            links.append(target)
    findings = []
    if han < 20 or english:
        findings.append('存在未翻译的英文开发说明')
    if links:
        findings.append('本地链接失效')
    return dict(path=relative(path), exists=True, sha256=digest(path),
                chinese_characters=han, english_prose=english, broken_links=links,
                findings=findings)


def source_info(task_id):
    folder = ROOT / 'src/phybench/tasks' / task_id
    result = dict(source_files=[], classes=[], views=[], camera_methods=[])
    for name in ('assets.py', 'isaac_scene.py', 'robot_free.py', 'visual_lab.py', 'visual.py', 'textures.py', 'instrument_panel.py'):
        path = folder / name
        if not path.is_file():
            continue
        result['source_files'].append(relative(path))
        tree = ast.parse(path.read_text(encoding='utf-8-sig'))
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef) and name in ('assets.py', 'isaac_scene.py'):
                result['classes'].append(node.name)
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == 'camera_view':
                result['camera_methods'].append(relative(path))
            if isinstance(node, ast.Assign):
                names = [t.id for t in node.targets if isinstance(t, ast.Name)]
                if any(n in ('VISUAL_VIEWS', 'views') for n in names):
                    try:
                        values = ast.literal_eval(node.value)
                        if isinstance(values, (list, tuple)):
                            result['views'].extend(v for v in values if isinstance(v, str))
                    except (ValueError, TypeError):
                        pass
    # Studio schemas are static public declarations, including legacy tasks.
    studio = folder / 'studio.py'
    if studio.exists():
        text = studio.read_text(encoding='utf-8-sig')
        for block in re.findall(r'[\'"]enum[\'"]\s*:\s*(\[[^\]]*\])', text):
            try:
                values = ast.literal_eval(block)
                if 'overview' in values:
                    result['views'].extend(v for v in values if isinstance(v, str))
            except (ValueError, SyntaxError):
                pass
    # Resolve the actual declared public enum, including aliases from contract.py.
    from phybench.studio.catalog import get_task_config
    result['views'] = []
    for tool in get_task_config(task_id).tools:
        if tool.get('name', '').startswith('observe'):
            result['views'].extend(tool.get('parameters', {}).get('properties', {}).get('view', {}).get('enum', []))
    result['views'] = sorted(set(result['views']))
    return result


def inspect_component(path):
    row = dict(file=relative(path), findings=[])
    try:
        stage = Usd.Stage.Open(str(path.resolve()))
        if not stage:
            raise ValueError('OpenUSD returned no stage')
        row['default_prim'] = str(stage.GetDefaultPrim().GetPath()) if stage.GetDefaultPrim() else None
        row['prims'] = sum(1 for _ in stage.Traverse())
        for error in stage.GetCompositionErrors():
            row['findings'].append(dict(severity='ERROR', code='COMPOSITION', message=str(error)))
        _, _, unresolved = UsdUtils.ComputeAllDependencies(str(path.resolve()))
        for dep in unresolved:
            row['findings'].append(dict(severity='WARN' if dep == 'OmniGlass.mdl' else 'ERROR',
                                        code='RUNTIME_MDL_UNVERIFIED' if dep == 'OmniGlass.mdl' else 'MISSING_DEPENDENCY',
                                        message=dep))
    except Exception as exc:
        row['findings'].append(dict(severity='ERROR', code='USD_OPEN', message=str(exc)))
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--snapshot-docs', action='store_true')
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    lint_spec = importlib.util.spec_from_file_location('asset_lint', Path(__file__).with_name('usd_scene_lint.py'))
    lint = importlib.util.module_from_spec(lint_spec)
    lint_spec.loader.exec_module(lint)
    registered = set(BUILTIN_TASKS.ids())
    paths = sorted(p for p in (ROOT / 'assets').rglob('*') if p.suffix.lower() in ('.usd', '.usda', '.usdc'))
    def check(path):
        if path.name.endswith(('_scene_layout.usda', '_scene_demo.usda')):
            row = lint.inspect(path, expected_root='/World')
        else:
            row = inspect_component(path)
        if not any(f['code'] == 'USD_OPEN' for f in row['findings']):
            stage = Usd.Stage.Open(str(path.resolve()))
            row['cameras'] = [str(p.GetPath()) for p in stage.Traverse() if p.IsA(UsdGeom.Camera)]
            row['geometry_count'] = sum(p.IsA(UsdGeom.Gprim) for p in stage.Traverse())
            row['placeholder'] = any('placeholder' in str(p.GetCustomData()).lower() for p in stage.GetPseudoRoot().GetChildren())
        row['sha256'] = digest(path)
        return row
    print(f'OpenUSD: {len(paths)} files; {len(registered)} registered tasks', flush=True)
    with ThreadPoolExecutor(max_workers=4) as pool:
        usd = list(pool.map(check, paths))
    (args.output / 'usd.json').write_text(json.dumps(usd, ensure_ascii=False, indent=2), encoding='utf-8')
    images = []
    for path in sorted(p for p in (ROOT / 'assets').rglob('*') if p.suffix.lower() in ('.png', '.jpg', '.jpeg')):
        row = dict(file=relative(path), sha256=digest(path))
        try:
            with Image.open(path) as img:
                row.update(size=list(img.size), mode=img.mode)
                img.verify()
        except Exception as exc:
            row['error'] = str(exc)
        images.append(row)
    (args.output / 'images.json').write_text(json.dumps(images, ensure_ascii=False, indent=2), encoding='utf-8')
    tasks = []
    for task_id in sorted(registered):
        spec = BUILTIN_TASKS.get(task_id)
        folder = ROOT / 'assets' / task_id
        readme = ROOT / spec.benchmark_dir / 'README.md'
        card = readme.read_text(encoding='utf-8-sig')
        task_usd = [r for r in usd if r['file'].startswith(f'assets/{task_id}/')]
        docs = [readme, *(folder.rglob('*.md'))]
        if args.snapshot_docs:
            for path in docs:
                target = args.output / 'original-docs' / relative(path)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(path.read_bytes())
        row = dict(id=task_id, title=card.splitlines()[0].lstrip('# '),
                   version=spec.metadata['version'], stage_path=spec.stage_path,
                   assets_dir=spec.assets_dir, source=source_info(task_id),
                   files=[dict(path=relative(p), bytes=p.stat().st_size) for p in sorted(folder.rglob('*')) if p.is_file()],
                   documents=[document(p) for p in docs],
                   missing_task_sections=[s for s in (SECTIONS if spec.metadata.get('evaluation_protocol')=='scientific-outcome-v1' else LEGACY_SECTIONS) if not re.search(r'^## '+re.escape(s)+r'\s*$', card, re.M)],
                   missing_asset_sections=[],
                   usd_errors=sum(f['severity']=='ERROR' for r in task_usd for f in r['findings']),
                   usd_warnings=sum(f['severity']=='WARN' for r in task_usd for f in r['findings']),
                   rtx_acceptance='未执行本轮真实RTX逐视角验收')
        asset_doc = folder / 'README.md'
        if asset_doc.is_file():
            text = asset_doc.read_text(encoding='utf-8-sig')
            row['missing_asset_sections'] = [s for s in ASSET_SECTIONS if s not in text]
        else:
            row['missing_asset_sections'] = list(ASSET_SECTIONS)
        row['layout_exists'] = (ROOT / spec.stage_path).exists()
        row['review_layout'] = relative(folder / 'layouts' / f'{task_id}_scene_layout.usda')
        row['demo_exists'] = (folder / 'layouts' / f'{task_id}_scene_demo.usda').exists()
        row['missing_task_tables'] = [name for name in ('仪器与工具', '视角', '难度')
                                      if not re.search(r'^\|\s*:?-', task_section(card, name), re.M)]
        row['undocumented_views'] = [view for view in row['source']['views']
                                    if view not in task_section(card, '视角')]
        tasks.append(row)
    summary = dict(tasks=len(tasks), usd_files=len(usd), images=len(images),
                   usd_findings=dict(Counter(f['severity'] for r in usd for f in r['findings'])),
                   image_errors=sum('error' in r for r in images),
                   missing_demos=[r['id'] for r in tasks if not r['demo_exists']],
                   unregistered_asset_dirs=[p.name for p in (ROOT / 'assets').iterdir() if p.is_dir() and p.name not in registered],
                   tasks_missing_chinese_asset_sections=[r['id'] for r in tasks if r['missing_asset_sections']],
                   task_table_gaps={r['id']: r['missing_task_tables'] for r in tasks if r['missing_task_tables']},
                   task_view_gaps={r['id']: r['undocumented_views'] for r in tasks if r['undocumented_views']},
                   visual_acceptance='本轮仅CPU结构与文件审查；RTX、遮挡、半分度读图未验收')
    (args.output / 'inventory.json').write_text(json.dumps(dict(summary=summary, tasks=tasks), ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(summary, ensure_ascii=False), flush=True)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
