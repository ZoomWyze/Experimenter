"""Declarative contract for the Fruit amino acid sample preparation diagnosis and recovery task."""

from phybench.core.task import TaskSpec, TrackSpec


TASK = TaskSpec(
    id="fruit_amino_acid_diagnosis",
    title="Sample Preparation Fault Diagnosis and Recovery Validation in Fruit Amino Acid Analysis",
    summary="Trace analyte mass through fruit extraction, SPE fractions and response controls; identify baseline or a supported preparation fault and verify fresh native recovery.",
    stage_path="assets/fruit_amino_acid_diagnosis/layouts/fruit_amino_acid_diagnosis_scene_layout.usda",
    assets_dir="assets/fruit_amino_acid_diagnosis",
    benchmark_dir="src/phybench/tasks/fruit_amino_acid_diagnosis",
    config_dir="src/phybench/tasks/fruit_amino_acid_diagnosis/configs",
    evaluator="phybench.tasks.fruit_amino_acid_diagnosis.evaluator:evaluate_episode",
    tracks=(
        TrackSpec(
            id="cli",
            title="Numerical Observation Track",
            runner="src/phybench/robot_free/runner.py",
            description="Event-linked sample mass, volume, separated peak area and pigment readings.",
            rendered=False,
            candidate_template="src/phybench/tasks/fruit_amino_acid_diagnosis/starters/cli/starter/solution.py",
            required_artifacts=("result.json", "full_result.json", "transcript.jsonl"),
        ),
        TrackSpec(
            id="visual",
            title="Visual Observation Track",
            runner="deploy/agent-studio/start.sh",
            description="Read sample labels, cartridge fractions and calibrated analyzer displays from Isaac RGB images.",
            rendered=True,
            candidate_template="src/phybench/tasks/fruit_amino_acid_diagnosis/starters/visual/starter.py",
            required_artifacts=("result.json", "full_result.json", "transcript.jsonl", "trajectory.jsonl"),
        ),
    ),
    metadata={
        "robot_present": False,
        "task_type": "diagnosis",
        "version": '5.8', "review_receipt_identifiers": ('sample_id',),
        'observation_review_protocol': 'required-scientific-review-v1', "evaluation_protocol": "scientific-result-only-v1",
        "condition_protocol": "law-observation-2x2-v1",
        "user_arithmetic_protocol": "bounded-user-arithmetic-v1",
        "public_precision_policy": "hidden-evaluation-precision-v1",
        "difficulties": ("L1", "L2", "L3", "L4"),
    },
)
