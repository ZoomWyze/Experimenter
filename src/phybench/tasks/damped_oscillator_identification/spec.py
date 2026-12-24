"""Declarative contract for the Damped Oscillator Parameter and Driven Response Identification task."""

from phybench.core.task import TaskSpec, TrackSpec


TASK = TaskSpec(
    id="damped_oscillator_identification",
    title="Damped Oscillator Parameter and Forced Response Identification",
    summary="Use independent free-decay and driven-response measurements to identify oscillator dynamics.",
    stage_path="assets/damped_oscillator_identification/layouts/damped_oscillator_identification_scene_layout.usda",
    assets_dir="assets/damped_oscillator_identification",
    benchmark_dir="src/phybench/tasks/damped_oscillator_identification",
    config_dir="src/phybench/tasks/damped_oscillator_identification/configs",
    evaluator="phybench.tasks.damped_oscillator_identification.evaluator:evaluate_episode",
    tracks=(
        TrackSpec(
            id="cli",
            title="Numerical Observation Track",
            runner="src/phybench/robot_free/runner.py",
            description="Measure one complete free-decay envelope and driven responses across frequency and drive amplitude.",
            rendered=False,
            candidate_template="src/phybench/tasks/damped_oscillator_identification/starters/cli/starter/solution.py",
            required_artifacts=("result.json", "full_result.json", "transcript.jsonl"),
        ),
        TrackSpec(
            id="visual",
            title="Visual Observation Track",
            runner="deploy/agent-studio/start.sh",
            description="Read the live displacement sensor and oscillator response plots in the Isaac RTX bench.",
            rendered=True,
            candidate_template="src/phybench/tasks/damped_oscillator_identification/starters/visual/starter.py",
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
        "instruments": ("motion sensor, 0.001 mm display and 0.1 degree phase display", "frequency generator, 0.01 Hz and 0.001 mm displays"),
    },
)
