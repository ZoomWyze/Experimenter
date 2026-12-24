"""Automatic discovery of task-owned Agent Studio plugins."""

from __future__ import annotations

import importlib
import copy
import json
from dataclasses import replace

from phybench.tasks import BUILTIN_TASKS
from phybench.core.task_selection import enabled_task_ids

from .contracts import DECISION_FIELD, StudioTask
from phybench.core.observation_review import schema as review_schema, PUBLIC_CONTRACT


def _blind_public_text(value: str) -> str:
    """Preserve the reviewed public prose and apply task-neutral wording."""
    from phybench.core.public_neutrality import neutral
    return neutral(value)


def _blind_public_tool(tool: dict, task_id: str = '') -> dict:
    item = copy.deepcopy(tool)
    name = str(item.get("name") or "")
    if name == "submit":
        item["description"] = "Submit the final scientific result for the current experiment."
    elif isinstance(item.get("description"), str):
        item["description"] = _blind_public_text(item["description"])
        if 'hidden specimen' in item['description'].lower():
            item['description'] = 'Integrate the supplied candidate parameters and specified history.'
    parameters = item.get("parameters")
    if isinstance(parameters, dict):
        parameters = dict(parameters)
        properties = parameters.get("properties")
        if isinstance(properties, dict):
            # A few legacy plugins carried the private report schema in their
            # own submit contract. Replace it with the same neutral slot used
            # by the common result-only projection, including nested schemas.
            private_report = properties.pop('measurement_assessment', None)
            for key in list(properties):
                if key in ('anomaly_detected', 'affected_readings',
                           'anomaly_event_ids', 'anomalous_readings'):
                    properties.pop(key, None)
                elif 'anomaly' in key.lower():
                    properties.pop(key, None)
            if private_report is not None and 'observation_review' not in properties:
                properties['observation_review'] = {
                    'type': 'object',
                    'description': PUBLIC_CONTRACT,
                    'additionalProperties': True,
                }
            properties = {key: dict(spec) if isinstance(spec, dict) else spec
                          for key, spec in properties.items()}
            if name == 'submit' and 'observation_review' in properties:
                properties['observation_review'] = review_schema(task_id)
            for spec in properties.values():
                if isinstance(spec, dict) and isinstance(spec.get("description"), str):
                    spec["description"] = _blind_public_text(spec["description"])
            parameters["properties"] = properties
        if isinstance(parameters.get('required'), list):
            parameters['required'] = [
                key for key in parameters['required']
                if key != 'measurement_assessment'
            ]
        item["parameters"] = parameters
    return item


def _blind_public_contract(studio: StudioTask) -> StudioTask:
    return replace(studio, task_prompt=_blind_public_text(studio.task_prompt),
                   tools=tuple(_blind_public_tool(tool, studio.task_id) for tool in studio.tools))


SYSTEM_INSTRUCTIONS = """You are an experimental agent in a simulated physics and chemistry laboratory.
You receive a user request, a task description, and only the listed functions. Use a function
whenever you need to act on the apparatus or look at it, and never invent measurements. To run the
full experiment, state a falsifiable hypothesis, make enough interventions, analyse the evidence,
and call submit.
You have at most 200 function requests per episode, including invalid requests and submit.

Your first function call other than help, observe and read functions must be state_hypothesis,
which records a falsifiable hypothesis. Every function call must include decision_summary: one short, public
lab-notebook sentence that states the evidence used, the immediate purpose, and the expected
information. Recover from tool errors. When the evidence is sufficient, explain the calculation
briefly and call submit. List every instrument reading you used in the measurements field of
submit; these readings are checked against what the instruments showed.
Unused exploratory records may be omitted, but retain suspect readings and their independent checks.
Each reported record is paired with a distinct acquired instrument record. Reopening the same record
does not create an independent measurement. Report the readings that support your calculation and keep each reported record paired with a
distinct acquired instrument record. Malformed or unpaired reported rows are invalid. Required key
evidence must be covered by matching readings. Consult help for the task-specific evidence contract.

When a function returns an image, read the instruments from its pixels. Take measurements only from
visible instrument markings and from the settings you chose. Do not infer values from file names or
tool metadata. Reply in English."""

# The one user message that starts every benchmark episode, for every task and level.
BENCHMARK_USER_MESSAGE = "Run the full experiment described in the task and submit your result."

OUTCOME_SYSTEM_INSTRUCTIONS = """You are an experimental agent in a simulated physics and chemistry laboratory.
Complete the stated scientific task using the available functions. Choose your own experimental
conditions, measurements and analysis within the published resource limits. Base reported
observations on what you actually acquire. You may record and revise hypotheses when useful.
Submit the requested final result when ready. Success is determined by the published outcome
and acquired-evidence criteria. No hypothesis-tool call or forced hypothesis revision is required.
Follow the task-specific identification and independent-validation requirements in help and tools.
You have at most 200 function requests per episode, including invalid requests and submit.
Every function request includes decision_summary, a short public lab-notebook note describing
its immediate purpose. For visual observations, obtain instrument readings from the images.
Reopening a record does not acquire a new independent measurement. Reply in English."""


RESULT_ONLY_SYSTEM_INSTRUCTIONS = """You are an experimental agent in a simulated physics and chemistry laboratory.
Complete the stated scientific task with the available functions and submit the final result.
Choose your own experiments and analysis within at most 200 function requests, including
invalid requests and submit. Success depends only on the published final scientific result,
submission validity and budget compliance. Use the final fields shown by the submit function.
observation_review is required in the final report and its correctness is assessed as part
of the scientific result. Use consistent with no listed readings, or questioned with the
reading identifiers and quantities specified by submit. This requirement applies to every task.
Hypotheses, measurement tables and predictions are optional; no experimental order or
minimum sample count is required.
decision_summary is a short public purpose note, never graded.
Report observations only from acquired instruments; read visual instruments from their pixels.
Consult help and submit for operating instructions, units and domains. Reply in English."""


def system_instructions_for(task):
    from phybench.tasks import get_task
    from phybench.core.outcomes import PROTOCOL
    from phybench.core.result_only import PROTOCOL as RESULT_ONLY_PROTOCOL
    if get_task(task.task_id).metadata.get('evaluation_protocol') == RESULT_ONLY_PROTOCOL:
        return RESULT_ONLY_SYSTEM_INSTRUCTIONS
    return (OUTCOME_SYSTEM_INSTRUCTIONS
            if get_task(task.task_id).metadata.get('evaluation_protocol') == PROTOCOL
            else SYSTEM_INSTRUCTIONS)


def discover_studio_tasks() -> dict[str, StudioTask]:
    """Discover optional ``phybench.tasks.<id>.studio:STUDIO`` contracts."""

    discovered: dict[str, StudioTask] = {}
    for task_id in enabled_task_ids(BUILTIN_TASKS.ids()):
        task_spec = BUILTIN_TASKS.get(task_id)
        module_name = f"phybench.tasks.{task_spec.id}.studio"
        try:
            module = importlib.import_module(module_name)
        except ModuleNotFoundError as exc:
            if exc.name == module_name:
                continue
            raise
        studio = getattr(module, "STUDIO", None)
        if not isinstance(studio, StudioTask):
            raise TypeError(f"{module_name}.STUDIO must be a StudioTask")
        if studio.task_id != task_spec.id:
            raise ValueError(
                f"Studio plugin id {studio.task_id!r} does not match task {task_spec.id!r}"
            )
        from phybench.core.public_precision import require_private_precision
        require_private_precision({'prompt':studio.task_prompt,'tools':studio.tools}, task_spec.id+'.source_studio')
        # Keep the same report contract and schema for every result-only task.
        if task_spec.metadata.get('evaluation_protocol') == 'scientific-result-only-v1':
            tools=[]
            for tool in studio.tools:
                item=dict(tool)
                if item.get('name') == 'submit':
                    parameters=dict(item.get('parameters') or {})
                    properties=dict(parameters.get('properties') or {})
                    # Publish the same required scientific report on every level;
                    # the actual reliability of this episode remains undisclosed.
                    properties['observation_review']=review_schema(task_spec.id)
                    required=[name for name in parameters.get('required', []) if name != 'measurement_assessment']
                    if 'observation_review' not in required:required.append('observation_review')
                    parameters['properties']=properties
                    parameters['required']=required
                    item['parameters']=parameters
                tools.append(item)
            studio=replace(studio,tools=tuple(tools))
        # Keep task-owned evidence contracts in the model-visible prompt. The
        # contract module is public by design; private difficulty state remains
        # in the model/evaluator and is never imported here.
        contract_prompt = _task_contract_prompt(task_spec.id, studio.task_prompt)
        if contract_prompt:
            studio = replace(
                studio,
                task_prompt=(
                    studio.task_prompt
                    + "\n\nPublic evidence contract:\n"
                    + contract_prompt
                ),
            )
        # Apply the same deterministic public projection after all task-owned
        # prompt/schema additions. Private acceptance and anomaly language is
        # retained only in evaluator-side state.
        studio = _blind_public_contract(studio)
        from phybench.core.discovery_contract import enabled, project_studio
        if enabled(task_spec.id):
            studio = project_studio(studio)
        elif task_spec.metadata.get('user_arithmetic_protocol') == 'bounded-user-arithmetic-v1':
            from phybench.robot_free.user_arithmetic import calculate_schema
            calc_tool = calculate_schema()
            tools = [t for t in studio.tools if t.get('name') != 'calculate']
            tools.append(calc_tool)
            studio = replace(studio, tools=tuple(tools))
        if task_spec.metadata.get('evaluation_protocol') == 'scientific-result-only-v1':
            studio=replace(studio,task_prompt=studio.task_prompt+'\n\n'+PUBLIC_CONTRACT)
        discovered[studio.task_id] = studio
    return dict(sorted(discovered.items()))


def _task_contract_prompt(task_id: str, existing_prompt: str = "") -> str:
    """Return public contract text from a task's optional contract module."""
    try:
        contract = importlib.import_module(f"phybench.tasks.{task_id}.contract")
    except ModuleNotFoundError as exc:
        if exc.name == f"phybench.tasks.{task_id}.contract":
            return ""
        raise
    parts: list[str] = []
    # Opt-in contracts keep their scientific prompt separate from help/schema.
    if getattr(contract, 'SCIENTIFIC_PROMPT_ONLY', False):
        return ''
    for name in ("PUBLIC", "PROMPT", "READING_CONTRACT", "EVIDENCE_PROMPT"):
        value = getattr(contract, name, None)
        if isinstance(value, str) and value.strip():
            parts.append(value.strip())
        elif isinstance(value, dict) and value:
            parts.append(json.dumps(value, ensure_ascii=True, sort_keys=True))
    # Prefer complete public constants first: PROMPT may already contain
    # EVIDENCE_PROMPT. Deduplicate exact text only; never paraphrase a rubric.
    unique = []
    for part in parts:
        if part in existing_prompt or any(part in other for other in unique):
            continue
        unique = [other for other in unique if other not in part]
        unique.append(part)
    retained, seen = [], set()
    for part in unique:
        for paragraph in part.split("\n\n"):
            if paragraph and paragraph not in existing_prompt and paragraph not in seen:
                retained.append(paragraph)
                seen.add(paragraph)
    return "\n\n".join(retained)


TASKS = discover_studio_tasks()


def get_task_config(task_id: str) -> StudioTask:
    try:
        return TASKS[task_id]
    except KeyError as exc:
        available = ", ".join(TASKS) or "none"
        raise ValueError(
            f"unknown studio task: {task_id}; available: {available}"
        ) from exc


__all__ = [
    "DECISION_FIELD",
    "SYSTEM_INSTRUCTIONS",
    "StudioTask",
    "TASKS",
    "discover_studio_tasks",
    "get_task_config",
]
