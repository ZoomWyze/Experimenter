"""Declarative contract for the Michelson interferometer gas refractivity task."""

from phybench.core.task import TaskSpec, TrackSpec


TASK = TaskSpec(
    id="michelson_refractivity_identification",
    title="Gas Refractivity Identification by Michelson Interferometry",
    summary="Identify gas refractivity from pressure-linked double-pass fringe counts.",
    stage_path="assets/michelson_refractivity_identification/layouts/michelson_refractivity_identification_scene_layout.usda",
    assets_dir="assets/michelson_refractivity_identification",
    benchmark_dir="src/phybench/tasks/michelson_refractivity_identification",
    config_dir="src/phybench/tasks/michelson_refractivity_identification/configs",
    evaluator="phybench.tasks.michelson_refractivity_identification.evaluator:evaluate_episode",
    tracks=(
        TrackSpec(
            id="cli",
            title="Numerical Observation Track",
            runner="src/phybench/robot_free/runner.py",
            description="Numeric instrument readings returned by the public tools for pressure sweeps and prediction.",
            rendered=False,
            candidate_template="src/phybench/tasks/michelson_refractivity_identification/starters/cli/starter/solution.py",
            required_artifacts=("result.json", "full_result.json", "transcript.jsonl"),
        ),
        TrackSpec(
            id="visual",
            title="Visual Observation Track",
            runner="deploy/agent-studio/start.sh",
            description="Instrument displays the agent must read from Isaac RGB observations, including independent rechecks.",
            rendered=True,
            candidate_template="src/phybench/tasks/michelson_refractivity_identification/starters/visual/starter.py",
            required_artifacts=("result.json", "full_result.json", "transcript.jsonl", "trajectory.jsonl"),
        ),
    ),
    metadata={
        "robot_present": False,
        "task_type": "identification",
        "version": '5.6',
        'scientific_answer_protocol': 'autonomous-response-model-v1',
        'observation_review_protocol': 'required-scientific-review-v1', "evaluation_protocol": "scientific-result-only-v1",

        "condition_protocol": "law-observation-2x2-v1",
        "user_arithmetic_protocol": "bounded-user-arithmetic-v1",
        "public_precision_policy": "hidden-evaluation-precision-v1",
        "difficulties": ("L1", "L2", "L3", "L4"),
        "wavelength_nm": 632.8,
        "cell_length_mm": 20.0,
    },
)
