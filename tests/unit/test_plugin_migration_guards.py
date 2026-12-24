"""Guard task-owned review and response-model implementations."""
import ast
import json
from pathlib import Path
import tempfile

from phybench.core.discovery_contract import enabled, task_contract
from phybench.core.discovery_result import response_plugin
from phybench.robot_free.plugins import get_robot_free_plugin


ROOT = Path(__file__).resolve().parents[2]
TASKS = json.loads((ROOT / 'tools/evaluation/formal_50_tasks.json').read_text(encoding='utf8'))['tasks']
REMOVED = ('measurement_targets_legacy', 'discovery_additional', 'discovery_systems')


def test_old_dispatch_modules_cannot_return():
    for root in (ROOT / 'src', ROOT / 'tools', ROOT / 'tests'):
        for path in root.rglob('*.py'):
            if path == Path(__file__):
                continue
            tree = ast.parse(path.read_text(encoding='utf8'), filename=str(path))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    names = [alias.name for alias in node.names]
                elif isinstance(node, ast.ImportFrom):
                    names = [node.module or ''] + [alias.name for alias in node.names]
                elif isinstance(node, ast.Call) and node.args and isinstance(node.args[0], ast.Constant):
                    names = [node.args[0].value] if isinstance(node.args[0].value, str) else []
                else:
                    continue
                assert not any(part in name.split('.') for part in REMOVED for name in names), (path, names)
    assert not (ROOT / 'src/phybench/tasks/measurement_targets_legacy.py').exists()
    assert not any((ROOT / 'src/phybench/core' / (name + '.py')).exists() for name in REMOVED[1:])


def test_shared_dispatch_does_not_name_tasks():
    for name in ('measurement_diagnosis.py', 'discovery_contract.py', 'discovery_result.py'):
        path = ROOT / 'src/phybench/core' / name
        tree = ast.parse(path.read_text(encoding='utf8'), filename=str(path))
        assert not {node.value for node in ast.walk(tree)
                    if isinstance(node, ast.Constant) and isinstance(node.value, str)}.intersection(TASKS)


def test_local_selectors_do_not_dispatch_other_tasks():
    for path in (ROOT / 'src/phybench/tasks').glob('*/measurement_targets.py'):
        tree = ast.parse(path.read_text(encoding='utf8'), filename=str(path))
        references = {node.value for node in ast.walk(tree)
                      if isinstance(node, ast.Constant) and isinstance(node.value, str)}
        assert not references.intersection(set(TASKS) - {path.parent.name}), path


def test_formal_tasks_own_review_and_discovery_hooks():
    with tempfile.TemporaryDirectory() as folder:
        for task in TASKS:
            plugin = get_robot_free_plugin(task)
            for factory in (plugin.create_lab, plugin.create_visual_lab):
                lab = factory(seed=0, difficulty='L1', output_dir=folder)
                assert callable(getattr(lab, 'private_measurement_targets', None)), task
                assert lab.private_measurement_targets() == [], task
            if enabled(task):
                assert len(task_contract(task)) == 4, task
                response = response_plugin(task)
                assert response.response_limits
                assert callable(response.response_queries)
                assert callable(response.response_truth)
