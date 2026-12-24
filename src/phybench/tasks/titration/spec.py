"""Declarative contract for the acid-base titration benchmark."""

from phybench.core.task import TaskSpec, TrackSpec


TASK = TaskSpec(
    id="titration",
    title="Unknown Acid System and Parameter Identification by Potentiometric Titration",
    summary=(
        "Design potentiometric titrations of an unknown acid with standardized NaOH to "
        "identify the acid system, its concentration, pKa values and a suitable indicator."
    ),
    stage_path="assets/titration/layouts/titration_scene_layout.usda",
    assets_dir="assets/titration",
    benchmark_dir="src/phybench/tasks/titration",
    config_dir="src/phybench/tasks/titration/configs",
    evaluator="phybench.tasks.titration.evaluator:evaluate_episode",
    tracks=(
        TrackSpec(
            id="cli",
            title="Numerical Observation Track",
            runner="src/phybench/robot_free/runner.py",
            description="Dispense titrant and read numeric burette and pH-meter values.",
            rendered=False,
            candidate_template="src/phybench/tasks/titration/starters/cli/starter/solution.py",
            required_artifacts=("result.json", "full_result.json", "transcript.jsonl"),
        ),
        TrackSpec(
            id="visual",
            title="Visual Observation Track",
            runner="deploy/agent-studio/start.sh",
            description=(
                "Read the burette meniscus and pH-meter LCD from "
                "Isaac RGB observations."
            ),
            rendered=True,
            candidate_template="src/phybench/tasks/titration/starters/visual/starter.py",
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
        "user_arithmetic_protocol": "bounded-user-arithmetic-v1",
        "public_precision_policy": "hidden-evaluation-precision-v1",
        "robot_present": False,
        "task_type": "identification",
        "version": '5.7', "review_receipt_identifiers": ('sample_id',),
        'scientific_answer_protocol': 'autonomous-response-model-v1',
        'observation_review_protocol': 'required-scientific-review-v1', "evaluation_protocol": "scientific-result-only-v1",
        "condition_protocol": "law-observation-2x2-v1",

        "difficulties": ("L1", "L2", "L3", "L4"),
        "titrant": "NaOH 0.1000 mol/L",
        "aliquot_ml": 25.0,
        "burette_capacity_ml": 50.0,
    },
)
