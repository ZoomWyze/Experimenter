"""Declarative contract for the Calorimeter parameter and fault diagnosis task."""

from phybench.core.task import TaskSpec, TrackSpec


TASK = TaskSpec(
    id="calorimeter_fault_diagnosis",
    title="Thermal Parameter Identification and Fault Diagnosis in Calorimetry",
    summary="Diagnose calorimeter thermal parameters and one probe or insulation fault, then verify an independent sample.",
    stage_path="assets/calorimeter_fault_diagnosis/layouts/calorimeter_fault_diagnosis_scene_layout.usda",
    assets_dir="assets/calorimeter_fault_diagnosis",
    benchmark_dir="src/phybench/tasks/calorimeter_fault_diagnosis",
    config_dir="src/phybench/tasks/calorimeter_fault_diagnosis/configs",
    evaluator="phybench.tasks.calorimeter_fault_diagnosis.evaluator:evaluate_episode",
    tracks=(
        TrackSpec(
            id="cli",
            title="Numerical Observation Track",
            runner="src/phybench/robot_free/runner.py",
            description="Numeric temperature, time and power readings returned by laboratory tools.",
            rendered=False,
            candidate_template="src/phybench/tasks/calorimeter_fault_diagnosis/starters/cli/starter/solution.py",
            required_artifacts=("result.json", "full_result.json", "transcript.jsonl"),
        ),
        TrackSpec(
            id="visual",
            title="Visual Observation Track",
            runner="deploy/agent-studio/start.sh",
            description="Rendered thermometer, power and timer instruments must be read from Isaac RGB observations.",
            rendered=True,
            candidate_template="src/phybench/tasks/calorimeter_fault_diagnosis/starters/visual/starter.py",
            required_artifacts=("result.json", "full_result.json", "transcript.jsonl", "trajectory.jsonl"),
        ),
    ),
    metadata={
        "robot_present": False,
        "task_type": "diagnosis",
        "version": '5.9', "review_receipt_identifiers": ('sample_id',),
        'observation_review_protocol': 'required-scientific-review-v1', "evaluation_protocol": "scientific-result-only-v1",
        "condition_protocol": "law-observation-2x2-v1",
        "user_arithmetic_protocol": "bounded-user-arithmetic-v1",
        "public_precision_policy": "hidden-evaluation-precision-v1",
        "difficulties": ("L1", "L2", "L3", "L4"),
    },
)
