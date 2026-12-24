"""Declarative contract for the Optical Correlation Identification task."""

from phybench.core.task import TaskSpec, TrackSpec


TASK = TaskSpec(
    id="bell_correlation_identification",
    title="Optical Correlation Identification",
    summary="Optical Correlation Identification",
    stage_path="assets/bell_correlation_identification/layouts/bell_correlation_identification_scene_layout.usda",
    assets_dir="assets/bell_correlation_identification",
    benchmark_dir="src/phybench/tasks/bell_correlation_identification",
    config_dir="src/phybench/tasks/bell_correlation_identification/configs",
    evaluator="phybench.tasks.bell_correlation_identification.evaluator:evaluate_episode",
    tracks=(
        TrackSpec(
            id="cli",
            title="Numerical Observation Track",
            runner="src/phybench/robot_free/runner.py",
            description="Read acquired quantized instruments and control the apparatus.",
            rendered=False,
            candidate_template="src/phybench/tasks/bell_correlation_identification/starters/cli/starter/solution.py",
            required_artifacts=("result.json", "full_result.json", "transcript.jsonl"),
        ),
        TrackSpec(
            id="visual",
            title="Visual Observation Track",
            runner="deploy/agent-studio/start.sh",
            description="Read actual instrument faces and curves from Isaac RTX images.",
            rendered=True,
            candidate_template="src/phybench/tasks/bell_correlation_identification/starters/visual/starter.py",
            required_artifacts=("result.json", "full_result.json", "transcript.jsonl", "trajectory.jsonl"),
        ),
    ),
    metadata={
        "robot_present": False,
        "task_type": "identification",
        "version": "1.11",
        "evaluation_protocol": "scientific-result-only-v1",
        "condition_protocol": "law-observation-2x2-v1",
        "observation_review_protocol": "required-scientific-review-v1",
        "user_arithmetic_protocol": "bounded-user-arithmetic-v1",
        "public_precision_policy": "hidden-evaluation-precision-v1",
        "difficulties": ("L1", "L2", "L3", "L4"),
    },
)
