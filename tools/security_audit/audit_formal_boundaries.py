"""CPU-only public-surface and USD metadata audit for the current formal set.

The JSON output intentionally contains task IDs, hashes, finding codes and
counts only. It never copies public text, USD string values, secrets or scoring
precision into the report.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import re
from pathlib import Path

from pxr import Usd

ROOT = Path(__file__).resolve().parents[2]
FORMAL = ROOT / 'tools/evaluation/formal_50_tasks.json'
SENSITIVE_NAME = re.compile(
    r'(^|[._:/ -])(hidden_truth|ground_truth|oracle|debug|evaluator|answer_key|'
    r'fault_label|true_fault|correct_answer|grading|acceptance_tolerance)([._:/ -]|$)', re.I)
SENSITIVE_VALUE = re.compile(
    r'(?i)(hidden[_ -]?(?:truth|parameter)|ground[_ -]?truth|oracle[_ -]?debug|'
    r'correct[_ -]?answer|answer[_ -]?key|evaluator[_ -]?(?:tolerance|threshold))')
NEGATED_DISCLOSURE = re.compile(r'(?i)\b(?:no|without|never|not)\s+(?:any\s+)?$')


def sensitive_value(value: str) -> bool:
    return any(SENSITIVE_VALUE.search(value[:match.start() + 1])
               and not NEGATED_DISCLOSURE.search(value[max(0, match.start() - 12):match.start()])
               for match in SENSITIVE_VALUE.finditer(value))


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def deployment_template_audit() -> dict:
    studio = (ROOT / 'deploy/agent-studio/start.sh').read_text(encoding='utf-8')
    isaac = (ROOT / 'deploy/isaac-webrtc/start.sh').read_text(encoding='utf-8')
    selector = (ROOT / 'deploy/lib/select-gpu.sh').read_text(encoding='utf-8')
    preflight = studio.find('tools.repository.check_capabilities')
    launch_runtime = studio.find('deploy/isaac-webrtc/start.sh')
    checks = {
        'capability_preflight_before_renderer_launch': preflight >= 0 and launch_runtime > preflight,
        'preflight_receives_privileged_overrides': 'PRIVILEGED_ENV_ARGS' in studio[:launch_runtime],
        'studio_cpu_only': 'NVIDIA_VISIBLE_DEVICES=void' in studio and '--gpus' not in studio,
        'renderer_uses_uuid_restricted_gpu': '--gpus "device=$VISIBLE_GPUS"' in isaac,
        'renderer_sets_same_visible_uuid': 'NVIDIA_VISIBLE_DEVICES="$VISIBLE_GPUS"' in isaac,
        'gpu_selector_limits_physical_devices_4_to_7': '[[ "$index" =~ ^[4-7]$' in selector,
        'gpu_selector_rejects_all_and_numeric_indices': 'only physical GPUs 4-7 are allowed' in selector,
    }

    runtime = (ROOT / 'src/phybench/studio/isaac_runtime.py').read_text(encoding='utf-8')
    forbidden_render_paths = ('AnnotatorRegistry', 'create_annotator', 'replicator.annotators',
                              'semantic_segmentation', 'instance_segmentation', 'distance_to_camera')
    render_checks = {
        'model_frames_use_viewport_rgb_file_capture': 'capture_viewport_to_file(' in runtime,
        'no_known_truth_label_render_annotators': not any(token in runtime for token in forbidden_render_paths),
    }
    checks.update(render_checks)
    return {'checks':checks, 'passed':all(checks.values()),
            'live_effective_configuration':'not inspected from this workstation'}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    selection = json.loads(FORMAL.read_text(encoding='utf-8'))['tasks']
    from phybench.tasks import BUILTIN_TASKS, get_task
    from phybench.core.public_precision import require_private_precision
    from phybench.robot_free.plugins import get_robot_free_plugin
    from phybench.robot_free.isolation import dispatch, public_tools
    from phybench.studio.catalog import get_task_config, system_instructions_for
    from tools.evaluation.run_numerical_model import numeric_task

    registered = set(BUILTIN_TASKS.ids())
    findings: list[dict] = []
    deployment = deployment_template_audit()
    for name, passed in deployment['checks'].items():
        if not passed:
            findings.append({'code':'DEPLOYMENT_TEMPLATE_CHECK_FAILED','check':name})
    surface_count = 0
    usd_count = 0
    usd_name_flags = 0
    usd_value_flags = 0
    usd_value_tasks = []
    task_rows = []
    for task_id in selection:
        task = get_task(task_id)
        plugin = get_robot_free_plugin(task_id)
        surfaces = []
        for difficulty in ('L1', 'L2', 'L3', 'L4'):
            for visual in (False, True):
                with __import__('tempfile').TemporaryDirectory(prefix='phybench-public-audit-') as tmp:
                    factory = plugin.create_visual_lab if visual else plugin.create_lab
                    lab = factory(seed=0, difficulty=difficulty, output_dir=tmp)
                    config = get_task_config(task_id) if visual else numeric_task(task_id, lab)
                    help_reply = dispatch(public_tools(lab), {'name':'help','args':[],'kwargs':{}})
                    surfaces.extend((config.task_prompt, config.tools,
                                     system_instructions_for(config), help_reply))
                    submit = next((tool for tool in config.tools if tool.get('name') == 'submit'), None)
                    if not submit or 'observation_review' not in submit.get('parameters', {}).get('required', []):
                        findings.append({'task':task_id,'code':'REVIEW_NOT_REQUIRED','track':'visual' if visual else 'cli'})
                    tool_names = [row.get('name','') for row in config.tools]
                    denied = [name for name in tool_names if name.startswith('_') or SENSITIVE_NAME.search(name)]
                    if denied:
                        findings.append({'task':task_id,'code':'PRIVILEGED_TOOL_NAME','track':'visual' if visual else 'cli','count':len(denied)})
                    # The public broker must return its fixed generic failure and
                    # must not serialize exceptions, paths or a canary string.
                    def explode(*_args, **_kwargs):
                        raise RuntimeError('SECURITY_AUDIT_CANARY /private/path traceback')
                    tools = public_tools(lab)
                    tools['help'] = explode
                    reply = dispatch(tools, {'name':'help','args':[],'kwargs':{}})
                    serialized = json.dumps(reply, ensure_ascii=False)
                    if 'SECURITY_AUDIT_CANARY' in serialized or 'traceback' in serialized.lower() or '/private/path' in serialized:
                        findings.append({'task':task_id,'code':'ERROR_DETAIL_EXPOSED','track':'visual' if visual else 'cli'})
                    surface_count += 1
        try:
            require_private_precision(surfaces)
        except Exception:
            findings.append({'task':task_id,'code':'PUBLIC_PRECISION_GUARD_REJECTED_SURFACE'})

        task_usd = 0
        folder = ROOT / 'assets' / task_id
        for usd_path in sorted(folder.rglob('*')):
            if usd_path.suffix.lower() not in ('.usd', '.usda', '.usdc'):
                continue
            task_usd += 1
            usd_count += 1
            try:
                stage = Usd.Stage.Open(str(usd_path.resolve()))
                if stage is None:
                    findings.append({'task':task_id,'code':'USD_OPEN_FAILED'})
                    continue
                for prim in stage.TraverseAll():
                    names = [str(prim.GetPath())]
                    attributes = list(prim.GetAttributes())
                    names += [attr.GetName() for attr in attributes]
                    names += [rel.GetName() for rel in prim.GetRelationships()]
                    metadata = prim.GetAllMetadata()
                    names += [str(k) for k in metadata]
                    for name in names:
                        if SENSITIVE_NAME.search(name):
                            usd_name_flags += 1
                    for value in metadata.values():
                        for item in _strings(value):
                            if sensitive_value(item):
                                usd_value_flags += 1
                    for attr in attributes:
                        for item in _strings(attr.Get()):
                            if sensitive_value(item):
                                usd_value_flags += 1
                        for value in attr.GetAllMetadata().values():
                            for item in _strings(value):
                                if sensitive_value(item):
                                    usd_value_flags += 1
                for value in stage.GetRootLayer().customLayerData.values():
                    for item in _strings(value):
                        if SENSITIVE_VALUE.search(item):
                            usd_value_flags += 1
            except Exception:
                findings.append({'task':task_id,'code':'USD_SCAN_FAILED'})
        runtime_scene_literals = _runtime_scene_literal_matches(folder)
        if runtime_scene_literals:
            findings.append({'task':task_id,'code':'SUSPICIOUS_RUNTIME_SCENE_LITERAL',
                             'count':runtime_scene_literals})
        if task_usd and _task_usd_sensitive_values(folder):
            usd_value_tasks.append(task_id)
        task_rows.append({'task':task_id,'version':task.metadata.get('version'),
                          'public_surface_cells':8,'usd_files':task_usd})

    if len(selection) != 50 or len(set(selection)) != 50 or not set(selection) <= registered:
        findings.append({'code':'FORMAL_SELECTION_INVALID'})
    if usd_name_flags:
        findings.append({'code':'SUSPICIOUS_USD_IDENTIFIER','count':usd_name_flags})
    report = {
        'schema':'phybench.formal-security-audit.v1',
        'scope':'current formal selection; CPU-only public API and authored USD layers',
        'formal_task_count':len(selection),
        'formal_selection_sha256':sha(FORMAL),
        'task_rows':task_rows,
        'public_surface_cells':surface_count,
        'usd_file_count':usd_count,
        'usd_sensitive_identifier_matches':usd_name_flags,
        'usd_sensitive_metadata_value_matches':usd_value_flags,
        'usd_metadata_value_flag_tasks':usd_value_tasks,
        'usd_metadata_unattributed_match_count':usd_value_flags,
        'deployment_template':deployment,
        'findings':findings,
        'result':'pass' if not findings and not usd_value_tasks else 'review_required',
        'limitations':['No RTX-generated runtime stage was opened.',
                       'No human pixel-readability test was run.',
                       'Live remote deployment configuration was not inspected.'],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k not in ('task_rows','findings','limitations')}, ensure_ascii=False))
    return int(bool(findings))


def _strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for key, item in value.items():
            yield str(key)
            yield from _strings(item)
    elif isinstance(value, (list, tuple)):
        for item in value:
            yield from _strings(item)


def _runtime_scene_literal_matches(task_folder: Path) -> int:
    """Check string literals sent into USD prim/attribute/metadata APIs."""
    matches = 0
    api_names = re.compile(r'^(?:DefinePrim|CreateAttribute|CreateRelationship|SetMetadata|SetCustomData|SetCustomDataByKey)$')
    for path in task_folder.rglob('*.py'):
        if '__pycache__' in path.parts:
            continue
        try:
            tree = ast.parse(path.read_text(encoding='utf-8-sig'))
        except (OSError, SyntaxError, UnicodeError):
            continue
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            function = node.func
            name = function.attr if isinstance(function, ast.Attribute) else function.id if isinstance(function, ast.Name) else ''
            if not api_names.fullmatch(name):
                continue
            for argument in (*node.args, *(keyword.value for keyword in node.keywords)):
                try:
                    literals = ast.literal_eval(argument)
                except (ValueError, TypeError, SyntaxError):
                    continue
                for value in _strings(literals):
                    if SENSITIVE_NAME.search(value) or sensitive_value(value):
                        matches += 1
    return matches


def _task_usd_sensitive_values(task_folder: Path) -> bool:
    for path in task_folder.rglob('*'):
        if path.suffix.lower() not in ('.usd', '.usda', '.usdc'):
            continue
        stage = Usd.Stage.Open(str(path.resolve()))
        if not stage:
            continue
        for prim in stage.TraverseAll():
            for value in prim.GetAllMetadata().values():
                if any(sensitive_value(item) for item in _strings(value)):
                    return True
            for attr in prim.GetAttributes():
                if any(sensitive_value(item) for item in _strings(attr.Get())):
                    return True
                if any(sensitive_value(item) for value in attr.GetAllMetadata().values()
                       for item in _strings(value)):
                    return True
        if any(sensitive_value(item) for item in _strings(stage.GetRootLayer().customLayerData)):
            return True
    return False


if __name__ == '__main__':
    raise SystemExit(main())
