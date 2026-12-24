"""Declarative contract for the Photoelectric Effect and Planck Constant Identification task."""

from phybench.core.task import TaskSpec, TrackSpec


TASK = TaskSpec(
    id="photoelectric_effect_identification",
    title="Photoelectric Parameter Identification via Stopping-Potential Measurements",
    summary="Identify h/e and cathode work function phi from stopping potential vs light frequency measurements.",
    stage_path="assets/photoelectric_effect_identification/layouts/photoelectric_effect_identification_scene_layout.usda",
    assets_dir="assets/photoelectric_effect_identification",
    benchmark_dir="src/phybench/tasks/photoelectric_effect_identification",
    config_dir="src/phybench/tasks/photoelectric_effect_identification/configs",
    evaluator="phybench.tasks.photoelectric_effect_identification.evaluator:evaluate_episode",
    tracks=(
        TrackSpec(
            id="cli",
            title="Numerical Observation Track",
            runner="src/phybench/robot_free/runner.py",
            description="Measure stopping potential at multiple light frequencies and fit the photoelectric relationship.",
            rendered=False,
            candidate_template="src/phybench/tasks/photoelectric_effect_identification/starters/cli/starter/solution.py",
            required_artifacts=("result.json", "full_result.json", "transcript.jsonl"),
        ),
        TrackSpec(
            id="visual",
            title="Visual Observation Track",
            runner="deploy/agent-studio/start.sh",
            description="Read the voltmeter, frequency selector, and ammeter displays in the Isaac RTX bench.",
            rendered=True,
            candidate_template="src/phybench/tasks/photoelectric_effect_identification/starters/visual/starter.py",
            required_artifacts=("result.json", "full_result.json", "transcript.jsonl", "trajectory.jsonl"),
        ),
    ),
    metadata={
        "robot_present": False,
        "task_type": "identification",
        "version": '5.7',
        'scientific_answer_protocol': 'autonomous-response-model-v1',
        'observation_review_protocol': 'required-scientific-review-v1', "evaluation_protocol": "scientific-result-only-v1",

        "condition_protocol": "law-observation-2x2-v1",
        "user_arithmetic_protocol": "bounded-user-arithmetic-v1",
        "public_precision_policy": "hidden-evaluation-precision-v1",
        "difficulties": ("L1", "L2", "L3", "L4"),
        "instruments": (
            "voltmeter, 0.01 V display",
            "frequency selector, 0.01 x10^14 Hz display",
        ),
    },
)
