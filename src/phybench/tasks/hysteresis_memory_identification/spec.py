"""Declarative contract for the Magnetic hysteresis memory identification task."""

from phybench.core.task import TaskSpec, TrackSpec


TASK = TaskSpec(
    id="hysteresis_memory_identification",
    title="History Dependence and Relaxation Identification in Magnetic Hysteresis",
    summary="Identify paired magnetic switching thresholds and effective relaxation using independent history paths.",
    stage_path="assets/hysteresis_memory_identification/layouts/hysteresis_memory_identification_scene_layout.usda",
    assets_dir="assets/hysteresis_memory_identification",
    benchmark_dir="src/phybench/tasks/hysteresis_memory_identification",
    config_dir="src/phybench/tasks/hysteresis_memory_identification/configs",
    evaluator="phybench.tasks.hysteresis_memory_identification.evaluator:evaluate_episode",
    tracks=(
        TrackSpec(
            id="cli",
            title="Numerical Observation Track",
            runner="src/phybench/robot_free/runner.py",
            description="Calibrated event-identified instrument displays.",
            rendered=False,
            candidate_template="src/phybench/tasks/hysteresis_memory_identification/starters/cli/starter/solution.py",
            required_artifacts=("result.json", "full_result.json", "transcript.jsonl"),
        ),
        TrackSpec(
            id="visual",
            title="Visual Observation Track",
            runner="deploy/agent-studio/start.sh",
            description="Read calibrated displays and experimental history from RTX instruments.",
            rendered=True,
            candidate_template="src/phybench/tasks/hysteresis_memory_identification/starters/visual/starter.py",
            required_artifacts=("result.json", "full_result.json", "transcript.jsonl", "trajectory.jsonl"),
        ),
    ),
    metadata={
        "robot_present": False, "task_type": "identification",

        "version": '5.8', "review_receipt_identifiers": ('event_id', 'point'),
        'scientific_answer_protocol': 'autonomous-response-model-v1',
        'observation_review_protocol': 'required-scientific-review-v1', "evaluation_protocol": "scientific-result-only-v1",

        "condition_protocol": "law-observation-2x2-v1",
        "user_arithmetic_protocol": "bounded-user-arithmetic-v1",
        "public_precision_policy": "hidden-evaluation-precision-v1",
        "difficulties": ("L1", "L2", "L3", "L4"),
    },
)
