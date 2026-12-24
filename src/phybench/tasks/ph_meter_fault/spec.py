"""Declarative contract for the pH-meter fault diagnosis task."""

from phybench.core.task import TaskSpec, TrackSpec
from .model import STANDARDS


TASK = TaskSpec(
    id="ph_meter_fault",
    title="pH Meter Calibration Fault Diagnosis and Measurement Correction",
    summary=(
        "Use certified buffers to find whether and how a pH meter is miscalibrated, estimate the fault "
        "and report the corrected pH of an unknown sample."
    ),
    # The station reuses the titration bench assets; only labels and liquid colours differ.
    stage_path="assets/ph_meter_fault/layouts/ph_meter_fault_scene_layout.usda",
    assets_dir="assets/ph_meter_fault",
    benchmark_dir="src/phybench/tasks/ph_meter_fault",
    config_dir="src/phybench/tasks/ph_meter_fault/configs",
    evaluator="phybench.tasks.ph_meter_fault.evaluator:evaluate_episode",
    tracks=(
        TrackSpec(
            id="cli",
            title="Numerical Observation Track",
            runner="src/phybench/robot_free/runner.py",
            description="Measure buffers and the sample and read numeric pH-meter values.",
            rendered=False,
            candidate_template="src/phybench/tasks/ph_meter_fault/starters/cli/starter/solution.py",
            required_artifacts=("result.json", "full_result.json", "transcript.jsonl"),
        ),
        TrackSpec(
            id="visual",
            title="Visual Observation Track",
            runner="deploy/agent-studio/start.sh",
            description="Read the pH-meter LCD and the colour-coded beaker from Isaac RGB observations.",
            rendered=True,
            candidate_template="src/phybench/tasks/ph_meter_fault/starters/visual/starter.py",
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
        "task_type": "diagnosis",
        "version": '7.8',
        'observation_review_protocol': 'required-scientific-review-v1', "evaluation_protocol": "scientific-result-only-v1",
        "condition_protocol": "law-observation-2x2-v1",
        "user_arithmetic_protocol": "bounded-user-arithmetic-v1",
        "public_precision_policy": "hidden-evaluation-precision-v1",
        "difficulties": ("L1", "L2", "L3", "L4"),
        "standards": dict(STANDARDS),
    },
)
