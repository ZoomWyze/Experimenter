"""Declarative contract for the one-dimensional collision task."""

from phybench.core.task import TaskSpec, TrackSpec


TASK = TaskSpec(
    id="collision_1d",
    title="Momentum Conservation and External Impulse Identification in One-Dimensional Collisions",
    summary=(
        "Design cart collisions, calibrate residual drag, pair photogate events, "
        "and distinguish conservation, isolated anomalies, and external impulse."
    ),
    stage_path="assets/collision_1d/layouts/collision_1d_scene_layout.usda",
    assets_dir="assets/collision_1d",
    benchmark_dir="src/phybench/tasks/collision_1d",
    config_dir="src/phybench/tasks/collision_1d/configs",
    evaluator="phybench.tasks.collision_1d.evaluator:evaluate_episode",
    tracks=(
        TrackSpec(
            id="cli",
            title="Numerical Observation Track",
            runner="src/phybench/robot_free/runner.py",
            description=(
                "Finite noisy photogate events and coast-calibration samples; "
                "no robot or renderer is required."
            ),
            rendered=False,
            candidate_template="src/phybench/tasks/collision_1d/starters/cli/starter/solution.py",
            required_artifacts=("result.json", "full_result.json", "transcript.jsonl", "dashboard.html"),
        ),
        TrackSpec(
            id="visual",
            title="Visual Observation Track",
            runner="deploy/agent-studio/start.sh",
            description=(
                "Isaac RGB instrument observations of carts, double photogates, and contact timing; "
                "numeric event arrays remain private to the evaluator."
            ),
            rendered=True,
            candidate_template="src/phybench/tasks/collision_1d/starters/visual/starter.py",
            required_artifacts=(
                "result.json", "full_result.json", "transcript.jsonl", "trajectory.jsonl",
                "trajectory_manifest.json", "agent_input.json", "dashboard.html", "replay.html",
            ),
        ),
    ),
    metadata={
        "difficulties": ("L1", "L2", "L3", "L4"),
        "version": '4.8', 'observation_review_protocol': 'required-scientific-review-v1', 'scientific_answer_protocol': 'autonomous-response-model-v1', "evaluation_protocol": "scientific-result-only-v1",
        "condition_protocol": "law-observation-2x2-v1",
        "user_arithmetic_protocol": "bounded-user-arithmetic-v1",
        "public_precision_policy": "hidden-evaluation-precision-v1", "task_type": "identification",
        "task_version": "collision-1d-2.0",
        "asset_version": "collision-assets-1.1",
        "benchmark_type": "agentic_physics",
        "robot_present": False,
        "difficulty_levels": ("L1", "L2", "L3", "L4"),
        "measurement_source": "signed double-photogate timestamps",
        "visual_measurement_source": "Isaac RGB instrument views",
        "visual_cameras": ("overview", "mass", "coast", "photogates"),
        "trajectory_schema_version": "phybench.studio.trajectory.v1",
    },
)
