"""Generate current task identities and navigation; --check rejects stale handoff indexes."""
from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

from phybench_v2 import KERNEL_VERSION
from phybench_v2.labs.base import _load_native_prototype
from phybench_v2.labs.p0 import DIRECT, REBUILT
from phybench_v2.registry import load_formal_50_ids

ROOT = Path(__file__).resolve().parents[2]
_CURRENT_VERSION = re.compile(r'当前(?:(?:比较|任务)?版本)?\s*`(\d+\.\d+)`')
_HEADER_VERSION = re.compile(r'版本 / 状态\s*\|\s*`(\d+\.\d+)`')


def validate_task_card(task, text):
    version = task.metadata['version']
    claims = _CURRENT_VERSION.findall(text) + _HEADER_VERSION.findall(text)
    if not claims or any(claim != version for claim in claims):
        raise ValueError(f'{task.id}: conflicting current task-card versions {claims}; registered {version}')
    plain = text.replace('`', '')
    if re.search(r'scientific_result_correct\s*只判(?:科学)?终态', plain):
        raise ValueError(f'{task.id}: scientific result must include observation_review')
    if re.search(r'observation_review\s*(?:是|为|属于|仅为)?\s*可选', plain):
        raise ValueError(f'{task.id}: observation_review cannot be optional')
    if '所有自报数字' in plain and '异常说明为可选' in plain:
        raise ValueError(f'{task.id}: ambiguous optional anomaly-report rule')

def task_identities():
    records = json.loads((ROOT / 'src/phybench_v2/data/task_identities.json').read_text(encoding='utf8'))
    tasks = [SimpleNamespace(
        id=item['id'], metadata=item['metadata'],
        tracks=[SimpleNamespace(id=track) for track in item['tracks']],
    ) for item in records]
    ids = tuple(task.id for task in tasks)
    if ids != load_formal_50_ids() or len(set(ids)) != 50:
        raise ValueError('V2 task identity snapshot must match the independent formal 50 selection')
    return tasks


def documents():
    tasks = task_identities()
    ids = {task.id for task in tasks}
    native = {}
    if ids != set(load_formal_50_ids()) or set(DIRECT) & set(REBUILT):
        raise ValueError('V2 route and formal selection drift')
    for task_id in sorted(ids):
        engine = (REBUILT | DIRECT).get(task_id)
        if engine is None:
            engine = type(_load_native_prototype(
                task_id, seed=0, difficulty='L1', episode_id='current-status'
            ))
        native[task_id] = engine
    counts = Counter(task.metadata['task_type'] for task in tasks)
    for task in tasks:
        expected = {
            'difficulties': ['L1', 'L2', 'L3', 'L4'],
            'evaluation_protocol': 'scientific-result-only-v1',
            'condition_protocol': 'law-observation-2x2-v1',
            'observation_review_protocol': 'required-scientific-review-v1',
            'public_precision_policy': 'hidden-evaluation-precision-v1',
        }
        for key, value in expected.items():
            if task.metadata.get(key) != value:
                raise ValueError(f'{task.id}: {key}={task.metadata.get(key)!r}; expected {value!r}')
    current = f'''# 当前源码状态

由 `tools/repository/update_current_status.py` 从 V2 自有身份快照生成；请勿手工维护任务身份。
修改任务后运行该脚本，交接/提交前使用 `--check`。本页只保留当前状态，不转抄历史通过率。

当前正式评测清单 **{len(tasks)} 项**：辨识 {counts['identification']}、诊断 {counts['diagnosis']}、配制 {counts['preparation']}。
所有任务均实现 L1–L4、cli/visual 双轨；必交 observation_review；验收精度全部私有。
清单与任务身份快照位于 V2 自有数据目录。开发主入口为 [V2 共享实验室](../src/phybench_v2/labs/__init__.py) `{KERNEL_VERSION}`。当前 {len(native)} 项均由 V2 原生任务模型承载，全部 {len(tasks)} 项（含 [SC8 的 {len(REBUILT)} 项](sc8-kernel.md)）已于 2026-12-24 经项目负责人 G01 人工审核通过。
V2 实验须同时记录注册版本、内核版本和实际求解器。开发规则见[实验规范](experiment-spec.md)。

当前身份已经因公开输入合同变更而升级。CPU、显示 oracle、RTX、人工读图、真实 agent、Linux 隔离和发布各层证据必须匹配当前版本及源码；本清单不声明这些层已经通过。

| 任务 / 唯一任务卡 | 类型 | 注册版本 | 档位 | 轨道 | V2 默认求解器 |
| --- | --- | --- | --- | --- | --- |
'''
    for task in tasks:
        levels = '/'.join(task.metadata['difficulties'])
        tracks = '/'.join(track.id for track in task.tracks)
        engine = native[task.id]
        route = f"[{engine.__name__}](../src/{engine.__module__.replace('.', '/')}.py)"
        current += f"| [{task.id}](v2_tasks/{task.id}.md) | {task.metadata['task_type']} | {task.metadata['version']} | {levels} | {tracks} | {route} |\n"
    result = {'docs/current-status.md': current,
              'docs/experiments.md': '# 实验清单\n\n当前任务身份、版本与档位统一见[生成状态页](current-status.md)。\n\n科学分级与必交可靠性结果见[实验规范](experiment-spec.md)，任务卡包含开发者私有答案，不作为模型输入。\n'}
    for kind, filename, title in [('identification', 'identification-audit.md', '辨识'),
                                  ('diagnosis', 'diagnosis-audit.md', '诊断'),
                                  ('preparation', 'preparation-audit.md', '配制')]:
        text = f'# {title}实验当前入口\n\n身份从注册表生成；完整状态见[生成状态页](current-status.md)，规则见[实验规范](experiment-spec.md)。\n\n所有任务四档双轨必交 observation_review；验收精度私有。逐层验证以当前身份的独立批次报告为准，本页不保留历史状态或通过率。\n\n| 当前任务卡 | 版本 |\n| --- | --- |\n'
        for task in tasks:
            if task.metadata['task_type'] == kind:
                engine = native[task.id]
                text += f"| [{task.id}](v2_tasks/{task.id}.md) · [{engine.__name__}](../src/{engine.__module__.replace('.', '/')}.py) | {task.metadata['version']} |\n"
        result['docs/' + filename] = text
    return result


def update(root=ROOT, *, check=False):
    stale = []
    for relative, content in documents().items():
        path = root / relative
        if check:
            if not path.is_file() or path.read_text(encoding='utf8') != content:
                stale.append(relative)
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding='utf8')
    if stale:
        raise ValueError('Stale current indexes: ' + ', '.join(stale))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    update(check=args.check)
    print('Current registered identities ' + ('verified' if args.check else 'updated'))


if __name__ == '__main__':
    main()
