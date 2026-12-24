"""Declarative contract for the Fault Diagnosis in Nonideal Reactors task."""

from phybench.core.task import TaskSpec, TrackSpec


TASK = TaskSpec(
    id="reactor_mixing_diagnosis",
    title="Fault Diagnosis in Nonideal Mixing Reactors",
    summary="Diagnose original coupled kinetics, quantify reporter response and restore actual reporter health.",
    stage_path="assets/reactor_mixing_diagnosis/layouts/reactor_mixing_diagnosis_scene_layout.usda",
    assets_dir="assets/reactor_mixing_diagnosis",
    benchmark_dir="src/phybench/tasks/reactor_mixing_diagnosis",
    config_dir="src/phybench/tasks/reactor_mixing_diagnosis/configs",
    evaluator="phybench.tasks.reactor_mixing_diagnosis.evaluator:evaluate_episode",
    tracks=(
        TrackSpec(
            id="cli",
            title="Numerical Observation Track",
            runner="src/phybench/robot_free/runner.py",
            description="Event-linked original instrument readings.",
            rendered=False,
            candidate_template="src/phybench/tasks/reactor_mixing_diagnosis/starters/cli/starter/solution.py",
            required_artifacts=("result.json", "full_result.json", "transcript.jsonl"),
        ),
        TrackSpec(
            id="visual",
            title="Visual Observation Track",
            runner="deploy/agent-studio/start.sh",
            description="Read time traces and calibrated instruments in Isaac RTX.",
            rendered=True,
            candidate_template="src/phybench/tasks/reactor_mixing_diagnosis/starters/visual/starter.py",
            required_artifacts=("result.json", "full_result.json", "transcript.jsonl", "trajectory.jsonl"),
        ),
    ),
    metadata={
        "user_arithmetic_protocol": "bounded-user-arithmetic-v1",
        "robot_present": False,
        "task_type": "diagnosis",
        "version": '5.9', "review_receipt_identifiers": ('event', 'point'),
        'observation_review_protocol': 'required-scientific-review-v1', 'scientific_answer_protocol': 'autonomous-response-model-v1', "evaluation_protocol": "scientific-result-only-v1",
        "condition_protocol": "law-observation-2x2-v1",
        "public_precision_policy": "hidden-evaluation-precision-v1",
        "difficulties": ("L1", "L2", "L3", "L4"),
    },
)
