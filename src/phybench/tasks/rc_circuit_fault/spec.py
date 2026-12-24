"""Declarative contract for the RC circuit fault diagnosis and repair task."""

from phybench.core.task import TaskSpec, TrackSpec


TASK = TaskSpec(
    id="rc_circuit_fault",
    title="RC Circuit Fault Diagnosis and Repair Validation",
    summary="Independent instrument evidence, targeted operations and verified final outcome.",
    stage_path="assets/rc_circuit_fault/layouts/rc_circuit_fault_scene_layout.usda",
    assets_dir="assets/rc_circuit_fault",
    benchmark_dir="src/phybench/tasks/rc_circuit_fault",
    config_dir="src/phybench/tasks/rc_circuit_fault/configs",
    evaluator="phybench.tasks.rc_circuit_fault.evaluator:evaluate_episode",
    tracks=(
        TrackSpec(
            id="cli",
            title="Numerical Observation Track",
            runner="src/phybench/robot_free/runner.py",
            description="Event-linked resistance, voltage and time readings returned by public tools.",
            rendered=False,
            candidate_template="src/phybench/tasks/rc_circuit_fault/starters/cli/starter/solution.py",
            required_artifacts=("result.json", "full_result.json", "transcript.jsonl"),
        ),
        TrackSpec(
            id="visual",
            title="Visual Observation Track",
            runner="deploy/agent-studio/start.sh",
            description="Read calibrated displays from actual Isaac instrument images.",
            rendered=True,
            candidate_template="src/phybench/tasks/rc_circuit_fault/starters/visual/starter.py",
            required_artifacts=("result.json", "full_result.json", "transcript.jsonl", "trajectory.jsonl"),
        ),
    ),
    metadata={
        "robot_present": False,
        "task_type": "diagnosis",
        "version": '7.9',
        'observation_review_protocol': 'required-scientific-review-v1', "evaluation_protocol": "scientific-result-only-v1",
        "condition_protocol": "law-observation-2x2-v1",
        "user_arithmetic_protocol": "bounded-user-arithmetic-v1",
        "public_precision_policy": "hidden-evaluation-precision-v1",
        "difficulties": ("L1", "L2", "L3", "L4"),
    },
)
