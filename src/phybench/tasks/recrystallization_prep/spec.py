"""Declarative contract for the Naphthalene recrystallization preparation task."""

from phybench.core.task import TaskSpec, TrackSpec


TASK = TaskSpec(
    id="recrystallization_prep",
    title="Naphthalene Purification by Recrystallization and Product Validation",
    summary="Measure solubility, compare trial crystallizations, then prepare and independently verify a high-purity naphthalene product.",
    stage_path="assets/recrystallization_prep/layouts/recrystallization_prep_scene_layout.usda",
    assets_dir="assets/recrystallization_prep",
    benchmark_dir="src/phybench/tasks/recrystallization_prep",
    config_dir="src/phybench/tasks/recrystallization_prep/configs",
    evaluator="phybench.tasks.recrystallization_prep.evaluator:evaluate_episode",
    tracks=(
        TrackSpec(
            id="cli",
            title="Numerical Observation Track",
            runner="src/phybench/robot_free/runner.py",
            description="Event-linked instrument displays returned by public tools.",
            rendered=False,
            candidate_template="src/phybench/tasks/recrystallization_prep/starters/cli/starter/solution.py",
            required_artifacts=("result.json", "full_result.json", "transcript.jsonl"),
        ),
        TrackSpec(
            id="visual",
            title="Visual Observation Track",
            runner="deploy/agent-studio/start.sh",
            description="Read event-linked balance, temperature and assay displays from Isaac RGB observations.",
            rendered=True,
            candidate_template="src/phybench/tasks/recrystallization_prep/starters/visual/starter.py",
            required_artifacts=("result.json", "full_result.json", "transcript.jsonl", "trajectory.jsonl"),
        ),
    ),
    metadata={
        "robot_present": False,
        "task_type": "preparation",
        "version": '5.7',
        'observation_review_protocol': 'required-scientific-review-v1', "evaluation_protocol": "scientific-result-only-v1",
        "condition_protocol": "law-observation-2x2-v1",
        "user_arithmetic_protocol": "bounded-user-arithmetic-v1",
        "public_precision_policy": "hidden-evaluation-precision-v1",
        "difficulties": ("L1", "L2", "L3", "L4"),
    },
)
