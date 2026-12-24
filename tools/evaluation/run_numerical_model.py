"""Run the configured model against the public numerical tools for every task.

This deliberately reuses the Studio Responses configuration and model loop,
but binds each episode to ``create_lab`` and never sends images. Configure the
same ``PHYBENCH_OPENAI_CONFIG`` used by the visual track before running.
"""
from __future__ import annotations

import argparse
import copy
import inspect
import hashlib
import sys
import time
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))

from phybench.agent.factory import build_model_client_from_env
from phybench.agent.openai_chat_completions import ChatCompletionsHTTPClient
from phybench.agent.openai_responses import OpenAIConfig, ResponsesHTTPClient
from phybench.core.execution import atomic_json
from phybench.robot_free.plugins import ROBOT_FREE_PLUGINS, get_robot_free_plugin
from phybench.studio.agent import StudioAgent, ModelOutputError, MAX_NO_TOOL_CALL_CONTINUATIONS
from phybench.studio.catalog import BENCHMARK_USER_MESSAGE, TASKS, SYSTEM_INSTRUCTIONS, system_instructions_for
from phybench.studio.contracts import StudioTask, function_schema
from phybench.robot_free.isolation import public_tools, dispatch, sanitize_public
from phybench.studio.retry_policy import transient_error, malformed_response, retry_delay_seconds, POLICY_VERSION
from phybench.agent.usage import TOOL_OUTPUT_ENCODING
from tools.evaluation.batch_core import (
    DEFAULT_RETRYABLE_FAILURE_CLASSES,
    run_task_attempts,
    summarize_batch_status,
    write_json_atomic,
)
from tools.evaluation.formal_tasks import formal_task_ids
from tools.evaluation.process_health import assess as assess_process_health
from tools.evaluation.process_health import episode_metrics, validate_baseline
from tools.evaluation.run_scope import validate_output_budget, validate_run_scope

TASK_IDS = tuple(task_id for task_id in formal_task_ids()
                 if task_id in TASKS and task_id in ROBOT_FREE_PLUGINS)

NUMERICAL_ANALYSIS_POLICIES = {
    'baseline': '',
    'domain-model-v1': """NUMERICAL EXPERIMENT ANALYSIS
The numerical observations are instrument displays, with their recorded conditions,
units and acquisition identifiers. Keep the conditions attached to the readings;
reopening a record is not an independent acquisition.
Choose experiments that distinguish plausible explanations of the observations.
A relationship answer describes the declared observable domain and all named inputs;
repeating one measured output does not describe how the apparatus responds to changes.
If the available evidence leaves a parameter or response unidentified, you may use
remaining requests to investigate it rather than substitute a nominal value.
When an arithmetic tool is available, it evaluates only your supplied numbers and
expressions. You may use it to fit your proposed relationship and compare its predictions
with acquired readings. It does not supply the specimen model or grade your answer.
Treat discrepancies as questions about both the proposed model and the particular
recorded observations; changing physical conditions alone does not make a reading faulty.
These are analysis suggestions, not a prescribed procedure or acceptance conditions.
No minimum number of experiments, calculation calls, or notebook entries is required.
Submit whenever your final result is ready, within the unchanged request budget.""",
}
NUMERICAL_ANALYSIS_POLICIES['public-review-v1'] = NUMERICAL_ANALYSIS_POLICIES['domain-model-v1']
NUMERICAL_ANALYSIS_POLICIES['quantitative-fit-v1'] = NUMERICAL_ANALYSIS_POLICIES['domain-model-v1'] + """
QUANTITATIVE MODEL CONSTRUCTION
Use general scientific and mathematical knowledge to propose computable models; do not
assume that textbook structure or one local interpolation is the complete relationship.
For each candidate structure, estimate shared parameters from the acquired numbers and
calculate its predictions at those same conditions. Compare those predictions with the
actual displays, including signs, units and every requested output. A qualitative match
does not establish a quantitative relationship. When a calculator is listed, use its
published language for these calculations rather than estimating all parameters mentally.
For nonlinear fits, the calculator's least_squares accepts a supplied residual lambda,
an initial parameter vector, one [lower,upper] pair per parameter, and an iteration count.
For example, for your own straight-line candidate and data vectors x and y, you can use
least_squares(lambda p: p[0]*x+p[1]-y,[1,0],[[-100,100],[-100,100]],128).
This is only a mathematical syntax example, not the apparatus law or parameter bounds.
Choose scientific structures, bounds and data appropriate to the public task yourself.
Check alternative structures when one shared model contradicts several observations.
Interpolation is an available representation, but its behavior between sampled settings
and its dependence on other declared inputs still need scientific consideration.
A plain-language explanation does not execute submit. Complete the result through the
published submit function when ready. No required sampling count or analysis route is added."""
NUMERICAL_ANALYSIS_POLICIES['resolution-aware-v1'] = NUMERICAL_ANALYSIS_POLICIES['quantitative-fit-v1'] + """
MEASUREMENT RESOLUTION AND IDENTIFIABILITY
Distinguish displayed precision from scientific parameter uncertainty. Many coordinates
on one displayed line or many reopened values from one event do not give independent
precision beyond the instrument's scale. Propagate rounding or scale uncertainty through
your proposed calculation before trusting a numerical parameter estimate.
When different parameters give the same coarse display, choose a condition that is more
sensitive to the uncertain parameter. Available presence/absence, sign changes, nulls,
thresholds or transitions can sometimes bracket a response more sharply than a coarse
amplitude display. You may locate such a transition using the controllable settings.
For comparisons or calibrations, hold the relevant matrix, units and preparation history
consistent; do not transfer a local linear coefficient across conditions without checking
that the observed response supports that transfer. These are general options, not an
assertion that any particular apparatus has a threshold or a prescribed procedure."""
NUMERICAL_ANALYSIS_POLICIES['computed-review-v1'] = NUMERICAL_ANALYSIS_POLICIES['resolution-aware-v1']
NUMERICAL_ANALYSIS_POLICIES['standard-optics-v1'] = NUMERICAL_ANALYSIS_POLICIES['resolution-aware-v1'] + """
STANDARD OPTICAL MEASUREMENT OPTION
For an optical bench that supports incidence from the medium into air, total internal
reflection offers a standard independent determination of the index at each available
wavelength: n=1/sin(theta_c), where theta_c is the critical incident angle in radians.
This is ordinary Snell-law optics, not a statement about the specimen's dispersion law.
You can bracket theta_c by one setting with a transmitted ray and another with total
internal reflection, then bisect using the public incident-angle control and ray-presence
readout. Emit and read the ray after every changed condition. A rounded transmitted angle
is distinct from total absence of a transmitted ray. Propagate the final angle interval
into an index interval. Compare at the different available wavelengths rather than assume
one index for all wavelengths. This option is useful when angle-display rounding limits
direct inversion of a single ray slope. Use the same result fields and reliability review;
no specific measurement count is an acceptance requirement."""
NUMERICAL_ANALYSIS_POLICIES['standard-optics-review-v1'] = NUMERICAL_ANALYSIS_POLICIES['standard-optics-v1'] + """
Resolve a broad critical-angle bracket by further measurements if it leaves your index
uncertain. Complete the index determination at each wavelength named by the public task;
one wavelength does not establish the others. Keep review of individual displayed angles
separate from the transmission-presence measurement: compare any suspicious ray slope
with an independently constrained physical index and the incident angle. Do not label a
whole event unreliable just because one displayed quantity is inconsistent. Your final
review should identify the particular acquired values supported as unreliable by the
available comparisons. This advice does not reveal whether this episode has any fault."""


def numerical_analysis_policy():
    policy = os.environ.get('PHYBENCH_NUMERICAL_ANALYSIS_POLICY', 'baseline')
    if policy not in NUMERICAL_ANALYSIS_POLICIES:
        raise ValueError('Unknown numerical analysis policy')
    return policy


class NumericalAgent(StudioAgent):
    """Studio's model/tool protocol with the visual reader path disabled."""

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("enable_visual_reader", False)
        super().__init__(*args, **kwargs)

    def _check_benchmark_identity(self):
        from phybench.core.provenance import capture_provenance
        from phybench.studio.benchmark_identity import model_settings
        current = {"runtime": capture_provenance(self.request_contract()),
                   "model_settings": model_settings(self.client)}
        if getattr(self, '_numeric_identity', None) is None:
            self._numeric_identity = current
        elif self._numeric_identity != current:
            raise RuntimeError('Numerical benchmark identity changed during episode')

    def _request_model(self, *, tools, tool_choice="auto", round_index=None, phase=None):
        # Numerical track sends only public JSON tool results. No image input or
        # visual review function is added to the model contract.
        kwargs = dict(instructions=self._instructions(), tools=list(tools), tool_choice=tool_choice)
        audit_args = dict(tools=tools, tool_choice=tool_choice, round_index=round_index, phase=phase)
        if getattr(self.client, 'supports_request_audit', False):
            kwargs['on_request'] = lambda audit: self._emit_model_request(**audit_args, transport=audit)
        for attempt in range(3):
            self._check_benchmark_identity()
            try:
                if not getattr(self.client, 'supports_request_audit', False):
                    self._emit_model_request(**audit_args)
                response = self.client.create(self.history, **kwargs)
                break
            except Exception as exc:
                if malformed_response(exc):
                    raise ModelOutputError(str(exc)) from exc
                if attempt == 2 or not transient_error(exc):
                    raise
                delay = retry_delay_seconds(attempt, exc)
                self.emit('model_transport_retry', {'attempt': attempt + 1, 'reason': 'transient_transport',
                          'transport_details': getattr(exc, 'transport_details', None),
                          'next_attempt': attempt + 2, 'delay_seconds': delay,
                          'phase': phase, 'round': round_index, 'retry_policy_version': POLICY_VERSION})
                time.sleep(delay)
        if numerical_analysis_policy() in ('public-review-v1', 'quantitative-fit-v1', 'resolution-aware-v1', 'computed-review-v1', 'standard-optics-review-v1'):
            from tools.evaluation.numerical_self_review import review_proposal
            self.computed_public_review=numerical_analysis_policy()=='computed-review-v1'
            return review_proposal(self, response, tools=tools, tool_choice=tool_choice,
                                  round_index=round_index, phase=phase)
        return response

    def _instructions(self):
        policy = NUMERICAL_ANALYSIS_POLICIES[numerical_analysis_policy()]
        return (system_instructions_for(self.task) + '\nThis track supplies public numerical observations; '
                'no images or shell are available.\n' + self.task.task_prompt
                + ('\n\n' + policy if policy else ''))

    def request_contract(self):
        contract = {'model': self.model, 'effective_instructions': self._instructions(),
                'function_schemas': list(self.task.tools), 'benchmark_user_message': BENCHMARK_USER_MESSAGE,
                'track': 'numeric-model', 'max_tool_requests': 100, 'max_rounds': self.max_rounds,
                'max_no_tool_call_continuations': MAX_NO_TOOL_CALL_CONTINUATIONS,
                'no_tool_call_continuation_scope': 'consecutive_responses_without_a_complete_tool_call',
                'incomplete_response_policy': 'audit_but_do_not_execute_or_retain_partial_output',
                'final_submission_policy': 'submit_only_on_last_round_or_last_tool_request',
                'reasoning_effort': self.client.config.reasoning_effort,
                'max_output_tokens': self.client.config.max_output_tokens, 'images': False,
                **{key: getattr(self.client.config, key) for key in ('temperature', 'top_p')
                   if getattr(self.client.config, key, None) is not None},
                'api_seed': self.client.config.api_seed,
                'model_revision': self.client.config.model_revision or None,
                'timeout_seconds': self.client.config.timeout_seconds,
                'timeout_semantics': 'socket_inactivity',
                'tool_output_encoding': TOOL_OUTPUT_ENCODING,
                'model_usage_policy': 'all model requests, including retries and final summaries; passive accounting, no equal-budget claim',
                'retry_policy_version': POLICY_VERSION, 'model_request_transient_retries': 2,
                'scientific_retries': 0, 'system_instructions': system_instructions_for(self.task),
                'evaluator_sha256': self.frozen_evaluator.identity['sha256'],
                'task_sha256': self.frozen_evaluator.identity['task_sha256'],
                'comparison_scope': 'public-numeric-tools; not a modality-only intervention'}
        if numerical_analysis_policy() != 'baseline':
            contract['numerical_analysis_policy'] = numerical_analysis_policy()
        if numerical_analysis_policy() in ('public-review-v1', 'quantitative-fit-v1', 'resolution-aware-v1', 'computed-review-v1', 'standard-optics-review-v1'):
            from tools.evaluation.numerical_self_review import POLICY, REVIEW_INSTRUCTIONS
            contract['numerical_self_review'] = dict(POLICY, instructions=REVIEW_INSTRUCTIONS)
            from tools.evaluation import numerical_self_review
            contract['numerical_self_review']['implementation_sha256'] = hashlib.sha256(
                Path(numerical_self_review.__file__).read_bytes()).hexdigest()
            if numerical_analysis_policy()=='computed-review-v1':
                contract['numerical_self_review']['public_arithmetic']='Evaluate proposed response on acquired rows with exactly matching public input/output names; show raw differences, no acceptance verdict.'
        return contract

    def _invoke(self, name, arguments, *, round_index=None):
        self._check_benchmark_identity()
        if getattr(self.lab, '_submitted_answer', None) is not None:
            return {'success': False, 'message': 'The submitted experiment is closed', 'observation': {}}
        result = dispatch(public_tools(self.lab), {'name': name, 'args': [], 'kwargs': arguments})
        def clean(value):
            if isinstance(value, dict):
                return {k: clean(v) for k, v in value.items() if k not in {'image_path', 'image_url', 'svg_path'}}
            if isinstance(value, list):
                return [clean(v) for v in value]
            return value
        return sanitize_public(clean(result))


def numeric_task(task_id, lab):
    from phybench.tasks import get_task
    metadata = get_task(task_id).metadata
    diagnosis_outcome = metadata.get('task_type') == 'diagnosis' and metadata.get('evaluation_protocol') == 'scientific-outcome-v1'
    preparation_outcome = metadata.get('task_type') == 'preparation' and metadata.get('evaluation_protocol') == 'scientific-outcome-v1'
    identification_outcome = metadata.get('task_type') == 'identification' and metadata.get('evaluation_protocol') == 'scientific-outcome-v1'
    result_only = metadata.get('evaluation_protocol') == 'scientific-result-only-v1'
    visual = TASKS[task_id]
    schemas = {tool['name']: tool for tool in visual.tools}
    tools = []
    for name, method in sorted(public_tools(lab).items()):
        signature = inspect.signature(method)
        if name in schemas and (((diagnosis_outcome or identification_outcome or result_only) and name == 'submit') or any(p.kind == p.VAR_KEYWORD for p in signature.parameters.values())):
            schema = copy.deepcopy(schemas[name])
            tools.append(schema)
            continue
        old = schemas.get(name, {}).get('parameters', {}).get('properties', {})
        props, required = {}, []
        for key, parameter in signature.parameters.items():
            if parameter.kind in (parameter.VAR_KEYWORD, parameter.VAR_POSITIONAL):
                raise ValueError(f'Unsupported public signature: {task_id}.{name}')
            if key in old:
                props[key] = copy.deepcopy(old[key])
            else:
                annotation = str(parameter.annotation)
                kind = next((v for k, v in [('bool','boolean'), ('int','integer'), ('float','number'), ('str','string'), ('list','array'), ('dict','object')] if k in annotation), None)
                if kind is None and parameter.default is not inspect.Parameter.empty and parameter.default is not None:
                    kind = {bool:'boolean', int:'integer', float:'number', str:'string', list:'array', dict:'object'}.get(type(parameter.default))
                props[key] = {'type': kind} if kind else {}
                if kind == 'array': props[key]['items'] = {}
            if parameter.default is inspect.Parameter.empty: required.append(key)
        tools.append(function_schema(name, schemas.get(name, {}).get('description') or f'Public numerical tool: {name}. See help for units and constraints.', props, tuple(required)))
    sequence, length = lab._sequence, len(lab._transcript)
    try:
        public_help = lab.help()['observation']
    finally:
        lab._sequence = sequence
        del lab._transcript[length:]
    prompt = 'Goal: ' + visual.title + '\nPublic numerical contract:\n' + json.dumps(public_help, ensure_ascii=False)
    if task_id in {'gravity', 'buffer_prep', 'spectral_mixture_prep', 'refraction', 'ph_meter_fault', 'rc_circuit_fault', 'friction', 'hall_transport_identification', 'hysteresis_memory_identification', 'isotope_flux_identification', 'membrane_transport_identification', 'michelson_refractivity_identification', 'nmr_mixture_identification', 'photoelectric_effect_identification', 'powder_lattice_identification', 'resistivity_interface_identification', 'restriction_map_identification', 'string_resonance_identification', 'thermal_conductivity_identification', 'titration', 'viscoelastic_recovery_identification'}:
        # Keep the scientific task neutral; apparatus and acceptance are in help/tools.
        prompt = visual.task_prompt
    if task_id in {'fruit_amino_acid_diagnosis', 'batch_distillation_prep'}:
        prompt += '\nTask evidence and outcome contract:\n' + visual.task_prompt
    if diagnosis_outcome or preparation_outcome or identification_outcome or result_only:
        # Migrated tasks keep the same scientific prompt on both tracks;
        # numerical observation details remain available through help and tools.
        prompt = visual.task_prompt
    # These adapters require raw instrument rows, not derived fit parameters.
    # Their public help does not specify the reading-ID grammar; keep the
    # published task contract when adapting its submit schema to numerical tools.
    if task_id == 'collision_1d' and not result_only:
        submit = next(tool for tool in tools if tool['name'] == 'submit')
        submit['description'] += ('\nRaw-reading submission contract: Every measurements row is '
                   '{instrument, reading_id, value, unit}. For mass, use the string form of '
                   'the calibration reading_id, measured_mass_kg, unit kg. For coast, use '
                   'calibration_id:zero-based sample index, samples[index].velocity_m_s, '
                   'unit m/s; include every sample of each calibration used. For photogates, '
                   'use event_id:0 and event_id:1, beam_times_s[0] and beam_times_s[1], '
                   'unit s. Submit raw signed timestamps, not calculated velocities. Include '
                   'all beam times for all events of each collision used, including suspect '
                   'events. Times are relative to the measured contact marker. Derived '
                   'velocities and conclusions belong in reasoning and conclusion fields.')
        descriptions = {
            'calibrate_mass': 'Read the calibrated mass-scale numerical display.',
            'run_coast_calibration': 'Acquire the signed velocity samples from a bidirectional coast-calibration display.',
            'configure_collision': 'Configure one collision condition; the next run acquires its photogate display.',
            'run_collision': 'Run the configured collision and read its calibrated photogate numerical display.',
        }
        for tool in tools:
            if tool['name'] in descriptions:
                tool['description'] = descriptions[tool['name']]
    return StudioTask(task_id=task_id, title=visual.title, subtitle='Numerical experiment', task_prompt=prompt, tools=tuple(tools))


def run_one(task_id: str, *, seed: int, difficulty: str, root: Path, client,
            require_model_revision: bool = True, output_dir: Path | None = None) -> dict:
    if require_model_revision and not str(getattr(client.config,'model_revision','')).strip():
        raise RuntimeError('Formal numerical evaluation requires an immutable OPENAI_MODEL_REVISION')
    out = output_dir if output_dir is not None else (root / task_id)
    out.mkdir(parents=True, exist_ok=True)
    plugin = get_robot_free_plugin(task_id)
    lab = plugin.create_lab(seed=seed, output_dir=out, difficulty=difficulty)
    events: list[dict] = []

    def emit(kind, payload):
        events.append({"type": kind, **payload})

    agent = NumericalAgent(task=numeric_task(task_id, lab), lab=lab, output_dir=out,
                           emit=emit, update_scene=lambda *_: None,
                           client=client, session_mode="benchmark")
    agent._check_benchmark_identity()
    atomic_json(out / 'benchmark_identity.json', agent._numeric_identity)
    atomic_json(out / 'agent_input.json', agent.request_contract())
    chat_exception = None
    try:
        agent.chat(BENCHMARK_USER_MESSAGE)
    except Exception as exc:
        chat_exception = exc
        emit('runner_error', {
            'error_type': type(exc).__name__,
            'message': str(exc)[:2000],
        })
    finally:
        atomic_json(out / 'events.json', events)
    result_path = out / "result.json"
    if not result_path.exists():
        from phybench.core.run_manifest import write_run_artifacts
        failure_class = agent.failure_class or (
            "transient_transport" if chat_exception is not None and transient_error(chat_exception)
            else "unclassified_environment"
        )
        failure = agent.frozen_evaluator.attach({
            "task": task_id, "seed": seed, "difficulty": difficulty, "status": "infra_error",
            "valid": False, "passed": False, "failure_class": failure_class,
            "reason": "Missing terminal evaluation",
            "provenance": agent._numeric_identity["runtime"], "tool_requests": agent.tool_requests,
            "track": "numeric-model", "execution_mode": "model-agent",
            "visual_input": False, "model": client.config.model,
        })
        atomic_json(result_path, failure)
        write_run_artifacts(out, task_id=task_id, seed=seed, difficulty=difficulty,
                            track="numeric-model", result=failure, events=events)
        return failure
    result = json.loads(result_path.read_text(encoding="utf-8"))
    result.update(numeric_benchmark_identity=agent._numeric_identity,
                  track="numeric-model", execution_mode="model-agent",
                  visual_input=False, model=client.config.model)
    revisions={str(row.get('model_revision')).strip() for row in events
               if row.get('type')=='model_response' and row.get('model_revision')}
    fingerprints={str(row.get('system_fingerprint')).strip() for row in events
                  if row.get('type')=='model_response' and row.get('system_fingerprint')}
    result['model_revision']=client.config.model_revision or (next(iter(revisions)) if len(revisions)==1 else None)
    result['observed_model_revisions']=sorted(revisions)
    result['observed_system_fingerprints']=sorted(fingerprints)
    atomic_json(result_path, result)
    full_path = out / "full_result.json"
    episode = json.loads(full_path.read_text(encoding="utf-8"))
    episode["result"] = result
    episode.update(track="numeric-model", execution_mode="model-agent", visual_input=False)
    atomic_json(full_path, episode)
    from phybench.core.run_manifest import write_run_artifacts
    write_run_artifacts(out, task_id=task_id, seed=seed, difficulty=difficulty,
                        track="numeric-model", result=result, events=events)
    return result


def _configure_env_from_config(config_path: Path, provider: str) -> None:
    resolved = str(config_path.resolve())
    text = config_path.read_text(encoding="utf-8", errors="replace") if config_path.is_file() else ""
    use_anthropic = provider == "anthropic" or (
        provider == "auto" and "ANTHROPIC_BASE_URL" in text and "OPENAI_BASE_URL" not in text
    )
    if use_anthropic:
        os.environ["PHYBENCH_ANTHROPIC_CONFIG"] = resolved
        os.environ.pop("PHYBENCH_OPENAI_CONFIG", None)
    else:
        os.environ["PHYBENCH_OPENAI_CONFIG"] = resolved


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default="runs/numerical-model")
    parser.add_argument("--seed", type=int, default=1000)
    parser.add_argument("--difficulty", choices=("L1", "L2", "L3", "L4"), default="L1")
    parser.add_argument("--task", choices=TASK_IDS, action="append")
    parser.add_argument('--config', type=Path, required=True)
    parser.add_argument('--provider', choices=("auto", "openai", "chat_completions", "anthropic"), default="auto")
    parser.add_argument('--model', default="", help='Optional model override for the configured provider.')
    parser.add_argument('--analysis-policy', choices=tuple(NUMERICAL_ANALYSIS_POLICIES), default='baseline',
                        help='Explicit, frozen numerical-agent strategy; applies to every difficulty.')
    parser.add_argument('--development', action='store_true',
                        help='Development run (seed < 1000); formal runs require an immutable provider revision.')
    parser.add_argument('--resume', action='store_true',
                        help='Resume an interrupted batch, skipping completed tasks and retrying infra_error.')
    parser.add_argument('--max-attempts', type=int, default=3,
                        help='Maximum attempts per task for retryable infrastructure failures.')
    parser.add_argument('--retry-delay', type=float, default=5.0,
                        help='Delay in seconds before retrying a retryable infrastructure failure.')
    parser.add_argument('--process-baseline', type=Path, default=None,
                        help='Optional passing anchor-probe metrics JSON; enables early process-health circuit breaker.')
    args = parser.parse_args(argv)
    if args.max_attempts < 1 or args.retry_delay < 0:
        parser.error("--max-attempts must be >= 1 and --retry-delay must be >= 0")
    try:
        validate_run_scope(args.seed, development=args.development, task_ids=args.task)
    except ValueError as exc:
        parser.error(str(exc))
    _configure_env_from_config(args.config, args.provider)
    os.environ['PHYBENCH_NUMERICAL_ANALYSIS_POLICY'] = args.analysis_policy
    if args.provider == "auto" and not args.model and not os.environ.get("PHYBENCH_ANTHROPIC_CONFIG"):
        config = OpenAIConfig.from_env()
        client = (
            ChatCompletionsHTTPClient(config)
            if getattr(config, "api_mode", "responses") == "chat_completions"
            else ResponsesHTTPClient(config)
        )
        config = getattr(client, "config", config)
    else:
        client = build_model_client_from_env(
            model=args.model or None,
            provider=None if args.provider == "auto" else args.provider,
        )
        config = client.config
    try:
        validate_output_budget(config.max_output_tokens, development=args.development)
    except ValueError as exc:
        raise RuntimeError(str(exc)) from exc
    if 'FILL_' in config.base_url or 'FILL_' in config.api_key:
        raise RuntimeError('Fill BASE_URL and API_KEY in the private configuration first')
    if not config.model.strip():
        raise RuntimeError("Model name must not be empty")

    process_baseline = None
    process_baseline_sha256 = None
    if args.process_baseline is not None:
        process_baseline = json.loads(args.process_baseline.read_text(encoding="utf-8"))
        if not isinstance(process_baseline, dict) or not process_baseline.get("probe_passed"):
            raise RuntimeError("Process-health baseline is missing or its anchor probe did not pass")
        validate_baseline(process_baseline)
        process_baseline_sha256 = hashlib.sha256(args.process_baseline.read_bytes()).hexdigest()

    selected_tasks = list(dict.fromkeys(args.task or TASK_IDS))
    from phybench.core.provenance import capture_provenance, fingerprint
    from phybench.studio.benchmark_identity import model_settings
    from phybench.tasks import get_task
    provenance = capture_provenance()
    task_contracts = {
        task_id: fingerprint({
            "version": get_task(task_id).metadata.get("version"),
            "evaluation_protocol": get_task(task_id).metadata.get("evaluation_protocol"),
            "task_prompt": TASKS[task_id].task_prompt,
            "tools": TASKS[task_id].tools,
            "system_instructions": system_instructions_for(TASKS[task_id]),
            "analysis_policy": args.analysis_policy,
        })
        for task_id in selected_tasks
    }
    root = Path(args.output)
    batch_config = {
        "schema": "ai4s-experimenter.development-numerical.v1" if args.development else "paired-numeric-model.v1",
        "purpose": "development" if args.development else "formal",
        "track": "numeric-model",
        "tasks": selected_tasks,
        "seed": args.seed,
        "difficulty": args.difficulty,
        "model": config.model,
        "analysis_policy": args.analysis_policy,
        "max_attempts": args.max_attempts,
        "process_baseline_sha256": process_baseline_sha256,
        "source_sha256": provenance["source_sha256"],
        "model_settings": (
            model_settings(client)
            if hasattr(client, "config")
            else {"model": config.model, "max_output_tokens": config.max_output_tokens}
        ),
        "task_contracts_sha256": fingerprint(task_contracts),
    }
    if args.resume:
        saved_config = json.loads((root / "batch-config.json").read_text(encoding="utf-8"))
        for key in (
            "tasks", "seed", "difficulty", "model", "analysis_policy", "purpose",
            "process_baseline_sha256", "source_sha256", "model_settings", "task_contracts_sha256",
        ):
            if saved_config.get(key) != batch_config.get(key):
                raise RuntimeError(f"Resume configuration mismatch: {key}")
    else:
        root.mkdir(parents=True, exist_ok=False)
        write_json_atomic(root / "batch-config.json", batch_config)

    rows = []
    health_rows = []
    guard_alert = None
    for task_id in selected_tasks:
        if guard_alert and guard_alert["status"] == "pause_and_alert":
            break
        task_dir = root / task_id

        def execute_attempt(_attempt_num: int, attempt_dir: Path, _task_id=task_id) -> dict:
            try:
                return run_one(
                    _task_id,
                    seed=args.seed,
                    difficulty=args.difficulty,
                    root=root,
                    client=client,
                    require_model_revision=not args.development,
                    output_dir=attempt_dir,
                )
            except Exception as exc:
                failure_class = "transient_transport" if transient_error(exc) else "unclassified_environment"
                row = {
                    "task": _task_id,
                    "seed": args.seed,
                    "difficulty": args.difficulty,
                    "status": "infra_error",
                    "valid": False,
                    "passed": False,
                    "score": 0.0,
                    "failure_class": failure_class,
                    "reason": f"{type(exc).__name__}: {str(exc)[:500]}",
                    "track": "numeric-model",
                    "model": config.model,
                }
                write_json_atomic(attempt_dir / "result.json", row)
                return row

        result = run_task_attempts(
            task_dir,
            resume=args.resume,
            max_attempts=args.max_attempts,
            retry_delay=args.retry_delay,
            retryable_classes=DEFAULT_RETRYABLE_FAILURE_CLASSES,
            execute_attempt=execute_attempt,
            on_retry=lambda num, r, _t=task_id: print(
                f"    {_t} attempt {num} retry ({r.get('failure_class')}): {r.get('reason')}",
                flush=True,
            ),
        )
        rows.append(result)
        if process_baseline is not None and result.get("status") in {"passed", "failed", "invalid"}:
            ev_path = task_dir / f"attempt-{len(list(task_dir.glob('attempt-*'))):06d}" / "events.json"
            task_events = json.loads(ev_path.read_text(encoding="utf-8")) if ev_path.is_file() else []
            health_rows.append(episode_metrics(result, task_events))
            guard_alert = assess_process_health(health_rows, process_baseline)
            write_json_atomic(
                root / "process-health.json",
                {
                    "schema": "phybench.process-health.v1",
                    "status": guard_alert["status"],
                    "alerts": guard_alert["alerts"],
                    "metrics": guard_alert["metrics"],
                    "probe_baseline": process_baseline,
                    "episodes": health_rows,
                },
            )
            if guard_alert["status"] == "pause_and_alert":
                write_json_atomic(
                    root / "guard-alert.json",
                    {
                        "schema": "phybench.process-health-alert.v1",
                        "action": "paused_before_next_episode",
                        **guard_alert,
                    },
                )
        batch_stats = summarize_batch_status(
            rows,
            expected_count=len(selected_tasks),
            paused_for_process_health=bool(guard_alert and guard_alert["status"] == "pause_and_alert"),
        )
        write_json_atomic(
            root / 'summary.json',
            {
                'schema': batch_config['schema'],
                'purpose': batch_config['purpose'],
                'track': 'numeric-model',
                'model': config.model,
                'seed': args.seed,
                'difficulty': args.difficulty,
                'tasks': rows,
                'complete': False,
                'batch_status': 'in_progress',
                'passed_count': batch_stats['passed_count'],
                'failed_count': batch_stats['failed_count'],
                'infra_error_count': batch_stats['infra_error_count'],
            },
        )
        print(task_id, result.get("status"), result.get("score"), flush=True)

    batch_stats = summarize_batch_status(
        rows,
        expected_count=len(selected_tasks),
        paused_for_process_health=bool(guard_alert and guard_alert["status"] == "pause_and_alert"),
    )
    summary = {
        "schema": batch_config["schema"],
        "purpose": batch_config["purpose"],
        "track": "numeric-model",
        "model": config.model,
        "seed": args.seed,
        "difficulty": args.difficulty,
        "tasks": rows,
        "complete": batch_stats["batch_status"] == "complete",
        "batch_status": batch_stats["batch_status"],
        "passed_count": batch_stats["passed_count"],
        "failed_count": batch_stats["failed_count"],
        "infra_error_count": batch_stats["infra_error_count"],
        "process_health": guard_alert,
        "requested_tasks": selected_tasks,
        "retry_policy_version": POLICY_VERSION,
    }
    write_json_atomic(root / "summary.json", summary)
    return batch_stats["exit_code"]


if __name__ == "__main__":
    raise SystemExit(main())
