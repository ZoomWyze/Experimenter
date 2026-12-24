"""Declarative contract for the Multi-range ammeter calibration and fault diagnosis task."""

from phybench.core.task import TaskSpec, TrackSpec


TASK = TaskSpec(
    id="ammeter_calibration_fault",
    title="Multi-Range Ammeter Calibration and Fault Diagnosis",
    summary="Calibrate two ammeter ranges, identify zero or shunt faults and verify a targeted repair at unused settings.",
    stage_path="assets/ammeter_calibration_fault/layouts/ammeter_calibration_fault_scene_layout.usda",
    assets_dir="assets/ammeter_calibration_fault",
    benchmark_dir="src/phybench/tasks/ammeter_calibration_fault",
    config_dir="src/phybench/tasks/ammeter_calibration_fault/configs",
    evaluator="phybench.tasks.ammeter_calibration_fault.evaluator:evaluate_episode",
    tracks=(
        TrackSpec(
            id="cli",
            title="Numerical Observation Track",
            runner="src/phybench/robot_free/runner.py",
            description="Read event-indexed instrument displays through public tools.",
            rendered=False,
            candidate_template="src/phybench/tasks/ammeter_calibration_fault/starters/cli/starter/solution.py",
            required_artifacts=("result.json", "full_result.json", "transcript.jsonl"),
        ),
        TrackSpec(
            id="visual",
            title="Visual Observation Track",
            runner="deploy/agent-studio/start.sh",
            description="Read calibrated instruments from Isaac RGB observations.",
            rendered=True,
            candidate_template="src/phybench/tasks/ammeter_calibration_fault/starters/visual/starter.py",
            required_artifacts=("result.json", "full_result.json", "transcript.jsonl", "trajectory.jsonl"),
        ),
    ),
    metadata={
        "robot_present": False,
        "task_type": "diagnosis",
        "version": '5.8',
        'observation_review_protocol': 'required-scientific-review-v1', "evaluation_protocol": "scientific-result-only-v1",
        "condition_protocol": "law-observation-2x2-v1",
        "user_arithmetic_protocol": "bounded-user-arithmetic-v1",
        "public_precision_policy": "hidden-evaluation-precision-v1",
        "difficulties": ("L1", "L2", "L3", "L4"),
    },
)
