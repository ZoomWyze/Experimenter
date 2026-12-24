"""Declarative contract for the Conductometric saponification kinetics task."""

from phybench.core.task import TaskSpec, TrackSpec


TASK = TaskSpec(
    id="conductometric_kinetics",
    title="Saponification Kinetics Identification by Conductometry",
    summary="Identify second-order saponification kinetics and effective ester concentration from calibrated conductivity time series.",
    stage_path="assets/conductometric_kinetics/layouts/conductometric_kinetics_scene_layout.usda",
    assets_dir="assets/conductometric_kinetics",
    benchmark_dir="src/phybench/tasks/conductometric_kinetics",
    config_dir="src/phybench/tasks/conductometric_kinetics/configs",
    evaluator="phybench.tasks.conductometric_kinetics.evaluator:evaluate_episode",
    tracks=(
        TrackSpec(
            id="cli",
            title="Numerical Observation Track",
            runner="src/phybench/robot_free/runner.py",
            description="Numeric conductivity, temperature and elapsed-time readings returned by laboratory tools.",
            rendered=False,
            candidate_template="src/phybench/tasks/conductometric_kinetics/starters/cli/starter/solution.py",
            required_artifacts=("result.json", "full_result.json", "transcript.jsonl"),
        ),
        TrackSpec(
            id="visual",
            title="Visual Observation Track",
            runner="deploy/agent-studio/start.sh",
            description="Rendered conductivity and temperature instruments must be read from Isaac RGB observations.",
            rendered=True,
            candidate_template="src/phybench/tasks/conductometric_kinetics/starters/visual/starter.py",
            required_artifacts=("result.json", "full_result.json", "transcript.jsonl", "trajectory.jsonl"),
        ),
    ),
    metadata={
        "robot_present": False,
        "task_type": "identification",
        "version": '5.10', "review_receipt_identifiers": ('sample_id',),
        'scientific_answer_protocol': 'autonomous-response-model-v1',
        'observation_review_protocol': 'required-scientific-review-v1', "evaluation_protocol": "scientific-result-only-v1",

        "condition_protocol": "law-observation-2x2-v1",
        "user_arithmetic_protocol": "bounded-user-arithmetic-v1",
        "public_precision_policy": "hidden-evaluation-precision-v1",
        "difficulties": ("L1", "L2", "L3", "L4"),
    },
)
