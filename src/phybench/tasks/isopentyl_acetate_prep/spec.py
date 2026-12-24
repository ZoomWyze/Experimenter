"""Declarative contract for the Isopentyl acetate reaction and product preparation task."""

from phybench.core.task import TaskSpec, TrackSpec


TASK = TaskSpec(
    id="isopentyl_acetate_prep",
    title="Isopentyl Acetate Synthesis and Purification",
    summary="Prepare an actual pooled ester product meeting purity, recovery, acid, water and mass limits.",
    stage_path="assets/isopentyl_acetate_prep/layouts/isopentyl_acetate_prep_scene_layout.usda",
    assets_dir="assets/isopentyl_acetate_prep",
    benchmark_dir="src/phybench/tasks/isopentyl_acetate_prep",
    config_dir="src/phybench/tasks/isopentyl_acetate_prep/configs",
    evaluator="phybench.tasks.isopentyl_acetate_prep.evaluator:evaluate_episode",
    tracks=(
        TrackSpec(
            id="cli",
            title="Numerical Observation Track",
            runner="src/phybench/robot_free/runner.py",
            description="Event-linked GC, acid/water assay, balance and fractionating-head displays.",
            rendered=False,
            candidate_template="src/phybench/tasks/isopentyl_acetate_prep/starters/cli/starter/solution.py",
            required_artifacts=("result.json", "full_result.json", "transcript.jsonl"),
        ),
        TrackSpec(
            id="visual",
            title="Visual Observation Track",
            runner="deploy/agent-studio/start.sh",
            description="Read actual calibrated analyzer, balance and head-temperature images and settled liquid layers.",
            rendered=True,
            candidate_template="src/phybench/tasks/isopentyl_acetate_prep/starters/visual/starter.py",
            required_artifacts=("result.json", "full_result.json", "transcript.jsonl", "trajectory.jsonl"),
        ),
    ),
    metadata={
        "robot_present": False,
        "task_type": "preparation",
        "version": '5.8', "review_receipt_identifiers": ('event',),
        'observation_review_protocol': 'required-scientific-review-v1', "evaluation_protocol": "scientific-result-only-v1",
        "condition_protocol": "law-observation-2x2-v1",
        "user_arithmetic_protocol": "bounded-user-arithmetic-v1",
        "public_precision_policy": "hidden-evaluation-precision-v1",
        "difficulties": ("L1", "L2", "L3", "L4"),
    },
)
