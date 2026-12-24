"""Declarative contract for the Solid-State Spinel Preparation and Phase Verification task."""

from phybench.core.task import TaskSpec, TrackSpec


TASK = TaskSpec(
    id="solid_state_spinel_preparation",
    title="Solid-State Spinel Preparation and Phase Verification",
    summary="Solid-State Spinel Preparation and Phase Verification",
    stage_path="assets/solid_state_spinel_preparation/layouts/solid_state_spinel_preparation_scene_layout.usda",
    assets_dir="assets/solid_state_spinel_preparation",
    benchmark_dir="src/phybench/tasks/solid_state_spinel_preparation",
    config_dir="src/phybench/tasks/solid_state_spinel_preparation/configs",
    evaluator="phybench.tasks.solid_state_spinel_preparation.evaluator:evaluate_episode",
    tracks=(
        TrackSpec(
            id="cli",
            title="Numerical Observation Track",
            runner="src/phybench/robot_free/runner.py",
            description="Read acquired quantized instruments and control the apparatus.",
            rendered=False,
            candidate_template="src/phybench/tasks/solid_state_spinel_preparation/starters/cli/starter/solution.py",
            required_artifacts=("result.json", "full_result.json", "transcript.jsonl"),
        ),
        TrackSpec(
            id="visual",
            title="Visual Observation Track",
            runner="deploy/agent-studio/start.sh",
            description="Read actual instrument faces and curves from Isaac RTX images.",
            rendered=True,
            candidate_template="src/phybench/tasks/solid_state_spinel_preparation/starters/visual/starter.py",
            required_artifacts=("result.json", "full_result.json", "transcript.jsonl", "trajectory.jsonl"),
        ),
    ),
    metadata={
        "robot_present": False,
        "task_type": "preparation",
        "version": "1.12",
        "evaluation_protocol": "scientific-result-only-v1",
        "condition_protocol": "law-observation-2x2-v1",
        "observation_review_protocol": "required-scientific-review-v1",
        "user_arithmetic_protocol": "bounded-user-arithmetic-v1",
        "public_precision_policy": "hidden-evaluation-precision-v1",
        "difficulties": ("L1", "L2", "L3", "L4"),
    },
)
