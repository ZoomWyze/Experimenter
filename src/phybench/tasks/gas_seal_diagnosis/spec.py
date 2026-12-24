"""Declarative contract for the Isothermal gas law and seal diagnosis task."""

from phybench.core.task import TaskSpec, TrackSpec


TASK = TaskSpec(
    id="gas_seal_diagnosis",
    title="Leak Diagnosis and Seal Repair in Isothermal Gas Systems",
    summary="Diagnose gas leakage using isothermal piston-volume holds and verify a targeted seal repair.",
    stage_path="assets/gas_seal_diagnosis/layouts/gas_seal_diagnosis_scene_layout.usda",
    assets_dir="assets/gas_seal_diagnosis",
    benchmark_dir="src/phybench/tasks/gas_seal_diagnosis",
    config_dir="src/phybench/tasks/gas_seal_diagnosis/configs",
    evaluator="phybench.tasks.gas_seal_diagnosis.evaluator:evaluate_episode",
    tracks=(
        TrackSpec(
            id="cli",
            title="Numerical Observation Track",
            runner="src/phybench/robot_free/runner.py",
            description="Event-linked instrument displays from the public tools.",
            rendered=False,
            candidate_template="src/phybench/tasks/gas_seal_diagnosis/starters/cli/starter/solution.py",
            required_artifacts=("result.json", "full_result.json", "transcript.jsonl"),
        ),
        TrackSpec(
            id="visual",
            title="Visual Observation Track",
            runner="deploy/agent-studio/start.sh",
            description="Read calibrated instruments and apparatus state from Isaac RGB images.",
            rendered=True,
            candidate_template="src/phybench/tasks/gas_seal_diagnosis/starters/visual/starter.py",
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
