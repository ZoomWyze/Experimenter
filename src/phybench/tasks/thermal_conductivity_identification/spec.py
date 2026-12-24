"""Declarative contract for the Metal Rod Thermal Conductivity Identification task."""

from phybench.core.task import TaskSpec, TrackSpec


TASK = TaskSpec(
    id="thermal_conductivity_identification",
    title="Metal Rod Thermal Conductivity Identification by Steady-State Conduction",
    summary="Identify thermal conductivity κ from steady-state temperature gradient along a heated metal rod.",
    stage_path="assets/thermal_conductivity_identification/layouts/thermal_conductivity_identification_scene_layout.usda",
    assets_dir="assets/thermal_conductivity_identification",
    benchmark_dir="src/phybench/tasks/thermal_conductivity_identification",
    config_dir="src/phybench/tasks/thermal_conductivity_identification/configs",
    evaluator="phybench.tasks.thermal_conductivity_identification.evaluator:evaluate_episode",
    tracks=(
        TrackSpec(
            id="cli",
            title="Numerical Observation Track",
            runner="src/phybench/robot_free/runner.py",
            description="Set heater power, wait for steady state, read thermocouple array, fit temperature profile to extract κ.",
            rendered=False,
            candidate_template="src/phybench/tasks/thermal_conductivity_identification/starters/cli/starter/solution.py",
            required_artifacts=("result.json", "full_result.json", "transcript.jsonl"),
        ),
        TrackSpec(
            id="visual",
            title="Visual Observation Track",
            runner="deploy/agent-studio/start.sh",
            description="Read temperature channels, heater power, and temperature profile in Isaac RTX.",
            rendered=True,
            candidate_template="src/phybench/tasks/thermal_conductivity_identification/starters/visual/starter.py",
            required_artifacts=("result.json", "full_result.json", "transcript.jsonl", "trajectory.jsonl"),
        ),
    ),
    metadata={
        "user_arithmetic_protocol": "bounded-user-arithmetic-v1",
        "public_precision_policy": "hidden-evaluation-precision-v1",
        "robot_present": False,
        "task_type": "identification",
        "version": '5.7', "review_receipt_identifiers": ('event_id',),
        'scientific_answer_protocol': 'autonomous-response-model-v1',
        'observation_review_protocol': 'required-scientific-review-v1', "evaluation_protocol": "scientific-result-only-v1",
        "condition_protocol": "law-observation-2x2-v1",

        "difficulties": ("L1", "L2", "L3", "L4"),
        "instruments": ("calibrated temperature array, 0.1 degC display", "power meter, 0.1 W display"),
    },
)
