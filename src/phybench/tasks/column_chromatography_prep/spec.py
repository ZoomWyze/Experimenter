"""Declarative contract for the Column chromatography separation and fraction preparation task."""

from phybench.core.task import TaskSpec, TrackSpec


TASK = TaskSpec(
    id="column_chromatography_prep",
    title="Target Fraction Preparation by Column Chromatography",
    summary="Use TLC scouting and measured column fractions to prepare and prepare an enriched product.",
    stage_path="assets/column_chromatography_prep/layouts/column_chromatography_prep_scene_layout.usda",
    assets_dir="assets/column_chromatography_prep",
    benchmark_dir="src/phybench/tasks/column_chromatography_prep",
    config_dir="src/phybench/tasks/column_chromatography_prep/configs",
    evaluator="phybench.tasks.column_chromatography_prep.evaluator:evaluate_episode",
    tracks=(
        TrackSpec(
            id="cli",
            title="Numerical Observation Track",
            runner="src/phybench/robot_free/runner.py",
            description="Event-linked numeric TLC, column, fraction and detector readings.",
            rendered=False,
            candidate_template="src/phybench/tasks/column_chromatography_prep/starters/cli/starter/solution.py",
            required_artifacts=("result.json", "full_result.json", "transcript.jsonl"),
        ),
        TrackSpec(
            id="visual",
            title="Visual Observation Track",
            runner="deploy/agent-studio/start.sh",
            description="Read TLC spots, column state, collected fractions and detector channels from Isaac RGB observations.",
            rendered=True,
            candidate_template="src/phybench/tasks/column_chromatography_prep/starters/visual/starter.py",
            required_artifacts=("result.json", "full_result.json", "transcript.jsonl", "trajectory.jsonl"),
        ),
    ),
    metadata={
        "robot_present": False,
        "task_type": "preparation",
        "version": '4.9', "review_receipt_identifiers": ('plate_id',),
        'observation_review_protocol': 'required-scientific-review-v1', "evaluation_protocol": "scientific-result-only-v1",
        "condition_protocol": "law-observation-2x2-v1",
        "user_arithmetic_protocol": "bounded-user-arithmetic-v1",
        "public_precision_policy": "hidden-evaluation-precision-v1",
        "difficulties": ("L1", "L2", "L3", "L4"),
    },
)
