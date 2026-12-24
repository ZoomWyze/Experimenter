"""Declarative contract for the Enzyme fractionation and active product preparation task."""

from phybench.core.task import TaskSpec, TrackSpec


TASK = TaskSpec(
    id="enzyme_fractionation_prep",
    title="Active Enzyme Purification by Fractional Salt Precipitation",
    summary="Prepare an actual active enzyme product by salt fractionation and finite-volume desalting.",
    stage_path="assets/enzyme_fractionation_prep/layouts/enzyme_fractionation_prep_scene_layout.usda",
    assets_dir="assets/enzyme_fractionation_prep",
    benchmark_dir="src/phybench/tasks/enzyme_fractionation_prep",
    config_dir="src/phybench/tasks/enzyme_fractionation_prep/configs",
    evaluator="phybench.tasks.enzyme_fractionation_prep.evaluator:evaluate_episode",
    tracks=(
        TrackSpec(
            id="cli",
            title="Numerical Observation Track",
            runner="src/phybench/robot_free/runner.py",
            description="Read original event-linked calibrated instrument displays and prepare the actual product.",
            rendered=False,
            candidate_template="src/phybench/tasks/enzyme_fractionation_prep/starters/cli/starter/solution.py",
            required_artifacts=("result.json", "full_result.json", "transcript.jsonl"),
        ),
        TrackSpec(
            id="visual",
            title="Visual Observation Track",
            runner="deploy/agent-studio/start.sh",
            description="Read the same physical instrument displays from Isaac RTX RGB observations.",
            rendered=True,
            candidate_template="src/phybench/tasks/enzyme_fractionation_prep/starters/visual/starter.py",
            required_artifacts=("result.json", "full_result.json", "transcript.jsonl", "trajectory.jsonl"),
        ),
    ),
    metadata={
        "robot_present": False,
        "task_type": "preparation",
        "version": '5.9', "review_receipt_identifiers": ('event',),
        'observation_review_protocol': 'required-scientific-review-v1', "evaluation_protocol": "scientific-result-only-v1",
        "condition_protocol": "law-observation-2x2-v1",
        "user_arithmetic_protocol": "bounded-user-arithmetic-v1",
        "public_precision_policy": "hidden-evaluation-precision-v1",
        "difficulties": ("L1", "L2", "L3", "L4"),
    },
)
