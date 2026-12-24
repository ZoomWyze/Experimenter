"""Declarative contract for the enthalpy-of-neutralization task."""

from phybench.core.task import TaskSpec, TrackSpec


TASK = TaskSpec(
    id="calorimetry",
    title="Molar Reaction Enthalpy by Calorimetry",
    summary=(
        "Measure the initial temperatures of two calibrated reactants, mix them in an insulated cup, "
        "and identify the effective molar reaction enthalpy and time-dependent heat response."
    ),
    stage_path="assets/calorimetry/layouts/calorimetry_scene_layout.usda",
    assets_dir="assets/calorimetry",
    benchmark_dir="src/phybench/tasks/calorimetry",
    config_dir="src/phybench/tasks/calorimetry/configs",
    evaluator="phybench.tasks.calorimetry.evaluator:evaluate_episode",
    tracks=(
        TrackSpec(
            id="cli",
            title="Numerical Observation Track",
            runner="src/phybench/robot_free/runner.py",
            description="Place the thermometer, mix, wait and read numeric temperatures.",
            rendered=False,
            candidate_template="src/phybench/tasks/calorimetry/starters/cli/starter/solution.py",
            required_artifacts=("result.json", "full_result.json", "transcript.jsonl"),
        ),
        TrackSpec(
            id="visual",
            title="Visual Observation Track",
            runner="deploy/agent-studio/start.sh",
            description="Read the liquid column of the thermometer from Isaac RGB observations.",
            rendered=True,
            candidate_template="src/phybench/tasks/calorimetry/starters/visual/starter.py",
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
        "robot_present": False,
        "task_type": "identification",
        "version": '5.6',
        'scientific_answer_protocol': 'autonomous-response-model-v1',
        'observation_review_protocol': 'required-scientific-review-v1', "evaluation_protocol": "scientific-result-only-v1",

        "condition_protocol": "law-observation-2x2-v1",
        "user_arithmetic_protocol": "bounded-user-arithmetic-v1",
        "public_precision_policy": "hidden-evaluation-precision-v1",
        "difficulties": ("L1", "L2", "L3", "L4"),
        "instruments": ("liquid-in-glass thermometer 10-50 C, 0.2 C divisions",),
    },
)
