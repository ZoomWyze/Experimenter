"""Declarative contract for the free-fall gravity benchmark."""

from phybench.core.task import TaskSpec, TrackSpec


TASK = TaskSpec(
    id="gravity",
    title="Gravitational Acceleration Investigation",
    summary=(
        "Design apple-drop experiments, estimate gravitational acceleration and give "
        "a quantitative scientific conclusion in an unknown simulated field."
    ),
    stage_path="assets/gravity/layouts/gravity_scene_layout.usda",
    assets_dir="assets/gravity",
    benchmark_dir="src/phybench/tasks/gravity",
    config_dir="src/phybench/tasks/gravity/configs",
    evaluator="phybench.tasks.gravity.evaluator:evaluate_episode",
    tracks=(
        TrackSpec(
            id="cli",
            title="Numerical Observation Track",
            runner="src/phybench/robot_free/runner.py",
            description="Release a known apple from controlled heights and read time-height samples.",
            rendered=False,
            candidate_template="src/phybench/tasks/gravity/starters/cli/starter/solution.py",
            required_artifacts=("result.json", "full_result.json", "transcript.jsonl"),
        ),
        TrackSpec(
            id="visual",
            title="Visual Observation Track",
            runner="deploy/agent-studio/start.sh",
            description="Read the ruler and the stopwatch in Isaac RGB images of each drop.",
            rendered=True,
            candidate_template="src/phybench/tasks/gravity/starters/visual/starter.py",
            required_artifacts=(
                "result.json",
                "full_result.json",
                "transcript.jsonl",
                "trajectory.jsonl",
                "trajectory_manifest.json",
                "agent_input.json",
                "replay.html",
            ),
        ),
    ),
    metadata={
        "robot_present": False,
        "task_type": "identification",
        "measurement_diagnosis": "localized-reading-v1",
        "review_receipt_identifiers": ("drop_id", "frame_index"),
        "version": '7.8',
        'observation_review_protocol': 'required-scientific-review-v1', "evaluation_protocol": "scientific-result-only-v1",
        "condition_protocol": "law-observation-2x2-v1",
        "user_arithmetic_protocol": "bounded-user-arithmetic-v1",
        "public_precision_policy": "hidden-evaluation-precision-v1",
        "difficulties": ("L1", "L2", "L3", "L4"),
        "apple_mass_g": 150,
        "height_range_m": (0.55, 2.25),
    },
)
