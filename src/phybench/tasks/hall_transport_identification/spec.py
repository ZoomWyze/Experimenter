"""Declarative contract for the Hall transport identification task."""

from phybench.core.task import TaskSpec, TrackSpec


TASK = TaskSpec(
    id="hall_transport_identification",
    title="Multicarrier Transport Identification from Hall and Magnetoresistance Measurements",
    summary="Identify competing response models through calibrated cross-condition measurements and prospective validation.",
    stage_path="assets/hall_transport_identification/layouts/hall_transport_identification_scene_layout.usda",
    assets_dir="assets/hall_transport_identification",
    benchmark_dir="src/phybench/tasks/hall_transport_identification",
    config_dir="src/phybench/tasks/hall_transport_identification/configs",
    evaluator="phybench.tasks.hall_transport_identification.evaluator:evaluate_episode",
    tracks=(
        TrackSpec(
            id="cli",
            title="Numerical Observation Track",
            runner="src/phybench/robot_free/runner.py",
            description="Immutable instrument readings with units and event identities.",
            rendered=False,
            candidate_template="src/phybench/tasks/hall_transport_identification/starters/cli/starter/solution.py",
            required_artifacts=("result.json", "full_result.json", "transcript.jsonl"),
        ),
        TrackSpec(
            id="visual",
            title="Visual Observation Track",
            runner="deploy/agent-studio/start.sh",
            description="Read physical instrument screens and curves from RTX observations.",
            rendered=True,
            candidate_template="src/phybench/tasks/hall_transport_identification/starters/visual/starter.py",
            required_artifacts=("result.json", "full_result.json", "transcript.jsonl", "trajectory.jsonl"),
        ),
    ),
    metadata={
        "robot_present": False,
        "task_type": "identification",
        "version": '5.7', "review_receipt_identifiers": ('event_id',),
        'scientific_answer_protocol': 'autonomous-response-model-v1',
        'observation_review_protocol': 'required-scientific-review-v1', "evaluation_protocol": "scientific-result-only-v1",

        "condition_protocol": "law-observation-2x2-v1",
        "user_arithmetic_protocol": "bounded-user-arithmetic-v1",
        "public_precision_policy": "hidden-evaluation-precision-v1",
        "difficulties": ("L1", "L2", "L3", "L4"),
    },
)
