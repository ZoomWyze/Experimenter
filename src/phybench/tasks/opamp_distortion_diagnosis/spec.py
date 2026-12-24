"""Declarative contract for the Operational amplifier distortion diagnosis task."""

from phybench.core.task import TaskSpec, TrackSpec


TASK = TaskSpec(
    id="opamp_distortion_diagnosis",
    title="Nonlinear Distortion and Fault Diagnosis in Operational Amplifiers",
    summary="Identify the original amplifier response and supply faults and restore actual healthy operation.",
    stage_path="assets/opamp_distortion_diagnosis/layouts/opamp_distortion_diagnosis_scene_layout.usda",
    assets_dir="assets/opamp_distortion_diagnosis",
    benchmark_dir="src/phybench/tasks/opamp_distortion_diagnosis",
    config_dir="src/phybench/tasks/opamp_distortion_diagnosis/configs",
    evaluator="phybench.tasks.opamp_distortion_diagnosis.evaluator:evaluate_episode",
    tracks=(
        TrackSpec(
            id="cli",
            title="Numerical Observation Track",
            runner="src/phybench/robot_free/runner.py",
            description="Event-linked calibrated sensor readings.",
            rendered=False,
            candidate_template="src/phybench/tasks/opamp_distortion_diagnosis/starters/cli/starter/solution.py",
            required_artifacts=("result.json", "full_result.json", "transcript.jsonl"),
        ),
        TrackSpec(
            id="visual",
            title="Visual Observation Track",
            runner="deploy/agent-studio/start.sh",
            description="Read physical instrument screens from Isaac RGB observations.",
            rendered=True,
            candidate_template="src/phybench/tasks/opamp_distortion_diagnosis/starters/visual/starter.py",
            required_artifacts=("result.json", "full_result.json", "transcript.jsonl", "trajectory.jsonl"),
        ),
    ),
    metadata={
        "robot_present": False,
        "task_type": "diagnosis",
        "version": '6.6',
        'scientific_answer_protocol': 'autonomous-response-model-v1',
        'observation_review_protocol': 'required-scientific-review-v1', "evaluation_protocol": "scientific-result-only-v1",
        "condition_protocol": "law-observation-2x2-v1",
        "user_arithmetic_protocol": "bounded-user-arithmetic-v1",
        "public_precision_policy": "hidden-evaluation-precision-v1",
        "difficulties": ("L1", "L2", "L3", "L4"),
    },
)
