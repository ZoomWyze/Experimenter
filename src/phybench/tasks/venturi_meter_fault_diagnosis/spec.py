"""Declarative contract for the Venturi meter fault diagnosis task."""

from phybench.core.task import TaskSpec, TrackSpec


TASK = TaskSpec(
    id="venturi_meter_fault_diagnosis",
    title="Pressure Measurement Fault Diagnosis in Venturi Flowmeters",
    summary="Calibrate an independent pressure-flow curve and diagnose, repair and verify a working pressure channel.",
    stage_path="assets/venturi_meter_fault_diagnosis/layouts/venturi_meter_fault_diagnosis_scene_layout.usda",
    assets_dir="assets/venturi_meter_fault_diagnosis",
    benchmark_dir="src/phybench/tasks/venturi_meter_fault_diagnosis",
    config_dir="src/phybench/tasks/venturi_meter_fault_diagnosis/configs",
    evaluator="phybench.tasks.venturi_meter_fault_diagnosis.evaluator:evaluate_episode",
    tracks=(
        TrackSpec(
            id="cli",
            title="Numerical Observation Track",
            runner="src/phybench/robot_free/runner.py",
            description="Event-linked pressure and volume-time collection displays.",
            rendered=False,
            candidate_template="src/phybench/tasks/venturi_meter_fault_diagnosis/starters/cli/starter/solution.py",
            required_artifacts=("result.json", "full_result.json", "transcript.jsonl"),
        ),
        TrackSpec(
            id="visual",
            title="Visual Observation Track",
            runner="deploy/agent-studio/start.sh",
            description="Read independent pressure gauges and collection instruments from Isaac RGB images.",
            rendered=True,
            candidate_template="src/phybench/tasks/venturi_meter_fault_diagnosis/starters/visual/starter.py",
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
