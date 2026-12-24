"""Declarative contract for the String standing waves and linear density task."""

from phybench.core.task import TaskSpec, TrackSpec


TASK = TaskSpec(
    id="string_resonance_identification",
    title="String Linear Density Identification by Standing-Wave Resonance",
    summary="Identify string density using paired optical phase profiles and cross-condition standing-wave resonances.",
    stage_path="assets/string_resonance_identification/layouts/string_resonance_identification_scene_layout.usda",
    assets_dir="assets/string_resonance_identification",
    benchmark_dir="src/phybench/tasks/string_resonance_identification",
    config_dir="src/phybench/tasks/string_resonance_identification/configs",
    evaluator="phybench.tasks.string_resonance_identification.evaluator:evaluate_episode",
    tracks=(
        TrackSpec(
            id="cli",
            title="Numerical Observation Track",
            runner="src/phybench/robot_free/runner.py",
            description="Event-linked instrument displays from the public tools.",
            rendered=False,
            candidate_template="src/phybench/tasks/string_resonance_identification/starters/cli/starter/solution.py",
            required_artifacts=("result.json", "full_result.json", "transcript.jsonl"),
        ),
        TrackSpec(
            id="visual",
            title="Visual Observation Track",
            runner="deploy/agent-studio/start.sh",
            description="Read calibrated instruments and apparatus state from Isaac RGB images.",
            rendered=True,
            candidate_template="src/phybench/tasks/string_resonance_identification/starters/visual/starter.py",
            required_artifacts=("result.json", "full_result.json", "transcript.jsonl", "trajectory.jsonl"),
        ),
    ),
    metadata={
        "user_arithmetic_protocol": "bounded-user-arithmetic-v1",
        "public_precision_policy": "hidden-evaluation-precision-v1",
        "robot_present": False,
        "task_type": "identification",
        "version": '5.10', "review_receipt_identifiers": ('sample_id',),
        'scientific_answer_protocol': 'autonomous-response-model-v1',
        'observation_review_protocol': 'required-scientific-review-v1', "evaluation_protocol": "scientific-result-only-v1",
        "condition_protocol": "law-observation-2x2-v1",

        "difficulties": ("L1", "L2", "L3", "L4"),
    },
)
