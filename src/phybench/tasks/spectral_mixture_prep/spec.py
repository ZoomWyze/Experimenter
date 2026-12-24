"""Declarative contract for the Two-component spectral mixture preparation task."""

from phybench.core.task import TaskSpec, TrackSpec
from .model import LEVELS


TASK = TaskSpec(
    id="spectral_mixture_prep",
    title="Two-Component Mixture Preparation under Spectroscopic Constraints",
    summary="Prepare an actual homogeneous two-component mixture meeting both concentration targets.",
    stage_path="assets/spectral_mixture_prep/layouts/spectral_mixture_prep_scene_layout.usda",
    assets_dir="assets/spectral_mixture_prep",
    benchmark_dir="src/phybench/tasks/spectral_mixture_prep",
    config_dir="src/phybench/tasks/spectral_mixture_prep/configs",
    evaluator="phybench.tasks.spectral_mixture_prep.evaluator:evaluate_episode",
    tracks=(
        TrackSpec(
            id="cli",
            title="Numerical Observation Track",
            runner="src/phybench/robot_free/runner.py",
            description="Event-linked absorbance and volume readings returned by public tools.",
            rendered=False,
            candidate_template="src/phybench/tasks/spectral_mixture_prep/starters/cli/starter/solution.py",
            required_artifacts=("result.json", "full_result.json", "transcript.jsonl"),
        ),
        TrackSpec(
            id="visual",
            title="Visual Observation Track",
            runner="deploy/agent-studio/start.sh",
            description="Read calibrated displays from actual Isaac instrument images.",
            rendered=True,
            candidate_template="src/phybench/tasks/spectral_mixture_prep/starters/visual/starter.py",
            required_artifacts=("result.json", "full_result.json", "transcript.jsonl", "trajectory.jsonl"),
        ),
    ),
    metadata={
        "robot_present": False,
        "task_type": "preparation",
        "version": '7.8', "review_receipt_identifiers": ('sample_id',),
        'observation_review_protocol': 'required-scientific-review-v1', "evaluation_protocol": "scientific-result-only-v1",
        "condition_protocol": "law-observation-2x2-v1",
        "user_arithmetic_protocol": "bounded-user-arithmetic-v1",
        "public_precision_policy": "hidden-evaluation-precision-v1",
        "difficulties": LEVELS,
    },
)
