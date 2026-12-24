"""Declarative contract for the Viscoelastic creep and recovery identification task."""

from phybench.core.task import TaskSpec, TrackSpec


TASK = TaskSpec(
    id="viscoelastic_recovery_identification",
    title="Viscoelastic Constitutive Identification from Creep and Recovery",
    summary="Identify hidden dynamic response using controlled interventions and prospective validation.",
    stage_path="assets/viscoelastic_recovery_identification/layouts/viscoelastic_recovery_identification_scene_layout.usda",
    assets_dir="assets/viscoelastic_recovery_identification",
    benchmark_dir="src/phybench/tasks/viscoelastic_recovery_identification",
    config_dir="src/phybench/tasks/viscoelastic_recovery_identification/configs",
    evaluator="phybench.tasks.viscoelastic_recovery_identification.evaluator:evaluate_episode",
    tracks=(
        TrackSpec(
            id="cli",
            title="Numerical Observation Track",
            runner="src/phybench/robot_free/runner.py",
            description="Event-identified calibrated instrument readings.",
            rendered=False,
            candidate_template="src/phybench/tasks/viscoelastic_recovery_identification/starters/cli/starter/solution.py",
            required_artifacts=("result.json", "full_result.json", "transcript.jsonl"),
        ),
        TrackSpec(
            id="visual",
            title="Visual Observation Track",
            runner="deploy/agent-studio/start.sh",
            description="Read physical probes and response plots from RTX images.",
            rendered=True,
            candidate_template="src/phybench/tasks/viscoelastic_recovery_identification/starters/visual/starter.py",
            required_artifacts=("result.json", "full_result.json", "transcript.jsonl", "trajectory.jsonl"),
        ),
    ),
    metadata={
        "user_arithmetic_protocol": "bounded-user-arithmetic-v1",
        "public_precision_policy": "hidden-evaluation-precision-v1",
        "robot_present": False,
        "task_type": "identification",
        "version": '5.7',
        'scientific_answer_protocol': 'autonomous-response-model-v1',
        'observation_review_protocol': 'required-scientific-review-v1', "evaluation_protocol": "scientific-result-only-v1",
        "condition_protocol": "law-observation-2x2-v1",

        "difficulties": ("L1", "L2", "L3", "L4"),
    },
)
