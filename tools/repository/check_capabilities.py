"""Validate executable plugin contracts without starting Kit or a paid model."""
import importlib
import importlib.util
import inspect
import json
import os
import re
import tempfile
from pathlib import Path

from phybench.robot_free.isolation import dispatch, public_tools
from phybench.core.public_precision import require_private_precision
from phybench.core.task_selection import enabled_task_ids
from phybench.robot_free.plugins import get_robot_free_plugin
from phybench.studio.catalog import get_task_config
from phybench.studio.contracts import DECISION_FIELD
from phybench.tasks import BUILTIN_TASKS
from phybench.core.discovery_contract import enabled as response_enabled, schema as response_schema
from phybench.core.observation_review import schema as review_schema
from tools.evaluation.formal_tasks import formal_task_ids

_PRIVILEGED_OVERRIDE = re.compile(r"(?i)^PHYBENCH_.*(?:ORACLE|TRUTH|DEBUG).*$")
_FALSE_VALUES = {"", "0", "false", "no", "off", "disabled"}


def check_privileged_overrides():
    enabled = sorted(name for name, value in os.environ.items()
                     if _PRIVILEGED_OVERRIDE.fullmatch(name)
                     and value.strip().lower() not in _FALSE_VALUES)
    if enabled:
        raise ValueError(f"Privileged visual override is enabled: {enabled}")


def check(task_id, output):
    plugin = get_robot_free_plugin(task_id)
    lab = plugin.create_lab(seed=0, output_dir=output / "numeric")
    tools = public_tools(lab)
    if any(not callable(method) for method in tools.values()):
        raise ValueError(f"{task_id}: non-callable public tool")
    studio = get_task_config(task_id)
    if plugin.create_visual_lab is None:
        raise ValueError(f"{task_id}: missing visual lab")
    visual = plugin.create_visual_lab(seed=0, output_dir=output / "visual")
    require_private_precision({'prompt': studio.task_prompt, 'tools': studio.tools}, task_id + '.studio')
    for track, instance in (('numeric', lab), ('visual', visual)):
        require_private_precision(instance.help(), task_id + '.' + track + '.source_help')
        reply = dispatch(public_tools(instance), {'name': 'help', 'args': [], 'kwargs': {}})
        require_private_precision(reply, task_id + '.' + track + '.help')
    for schema in studio.tools:
        method = getattr(visual, schema["name"], None)
        if not callable(method):
            raise ValueError(f"{task_id}: unavailable visual tool {schema['name']}")
        parameters = inspect.signature(method).parameters
        declared = set(schema.get("parameters", {}).get("properties", {})) - {DECISION_FIELD}
        # The public broker translates review fields and response programs;
        # native lab signatures alone are not the executable public interface.
        properties = schema.get("parameters", {}).get("properties", {})
        result_only = BUILTIN_TASKS.get(task_id).metadata.get('evaluation_protocol') == 'scientific-result-only-v1'
        if schema['name'] == 'submit' and result_only:
            if properties.get('observation_review') != review_schema(task_id):
                raise ValueError(f'{task_id}: public review schema does not match the broker')
            declared.discard('observation_review')
            if response_enabled(task_id):
                if declared != {'response_model', 'reasoning'} or properties.get('response_model') != response_schema(task_id):
                    raise ValueError(f'{task_id}: response schema does not match the broker')
                continue
        if schema['name'] == 'state_hypothesis' and response_enabled(task_id):
            if declared != {'statement', 'prediction'}:
                raise ValueError(f'{task_id}: notebook schema does not match the broker')
            continue
        if not any(value.kind == inspect.Parameter.VAR_KEYWORD for value in parameters.values()) and not declared <= parameters.keys():
            raise ValueError(f"{task_id}: schema does not match {schema['name']}")
    scene = importlib.util.find_spec(f"phybench.tasks.{task_id}.isaac_scene") is not None
    replay_name = f"phybench.tasks.{task_id}.isaac_replay"
    replay = importlib.util.find_spec(replay_name) is not None
    if replay and not callable(getattr(importlib.import_module(replay_name), "render_episode", None)):
        raise ValueError(f"{task_id}: replay module has no renderer")
    return {"task": task_id, "numeric_tools": len(tools), "visual_tools": len(studio.tools),
            "scene_module": scene, "offline_replay": replay}


def main():
    check_privileged_overrides()
    status_spec = importlib.util.spec_from_file_location(
        '_phybench_current_status', Path(__file__).with_name('update_current_status.py'))
    status_module = importlib.util.module_from_spec(status_spec)
    status_spec.loader.exec_module(status_module)
    status_module.update(check=True)
    selected = enabled_task_ids(formal_task_ids())
    with tempfile.TemporaryDirectory() as directory:
        rows = [check(task_id, Path(directory) / task_id) for task_id in selected]
    print(json.dumps(rows, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
