"""Declarative contract for the Batch distillation separation and fraction preparation task."""

from phybench.core.task import TaskSpec, TrackSpec


TASK = TaskSpec(
    id="batch_distillation_prep",
    title="Binary Mixture Preparation by Batch Distillation",
    summary="Use equilibrium and batch-cut composition data to prepare and independently verify a target binary fraction blend.",
    stage_path="assets/batch_distillation_prep/layouts/batch_distillation_prep_scene_layout.usda",
    assets_dir="assets/batch_distillation_prep",
    benchmark_dir="src/phybench/tasks/batch_distillation_prep",
    config_dir="src/phybench/tasks/batch_distillation_prep/configs",
    evaluator="phybench.tasks.batch_distillation_prep.evaluator:evaluate_episode",
    tracks=(
        TrackSpec(
            id="cli",
            title="Numerical Observation Track",
            runner="src/phybench/robot_free/runner.py",
            description="Event-linked temperature, refractive index, fraction volume and product readings.",
            rendered=False,
            candidate_template="src/phybench/tasks/batch_distillation_prep/starters/cli/starter/solution.py",
            required_artifacts=("result.json", "full_result.json", "transcript.jsonl"),
        ),
        TrackSpec(
            id="visual",
            title="Visual Observation Track",
            runner="deploy/agent-studio/start.sh",
            description="Read the still, labeled cuts, thermometer and refractometer from Isaac RGB images.",
            rendered=True,
            candidate_template="src/phybench/tasks/batch_distillation_prep/starters/visual/starter.py",
            required_artifacts=("result.json", "full_result.json", "transcript.jsonl", "trajectory.jsonl"),
        ),
    ),
    metadata={
        "robot_present": False,
        "task_type": "preparation",
        "version": '5.8', "review_receipt_identifiers": ('sample_id',),
        'observation_review_protocol': 'required-scientific-review-v1', "evaluation_protocol": "scientific-result-only-v1",
        "condition_protocol": "law-observation-2x2-v1",
        "user_arithmetic_protocol": "bounded-user-arithmetic-v1",
        "public_precision_policy": "hidden-evaluation-precision-v1",
        "difficulties": ("L1", "L2", "L3", "L4"),
    },
)
