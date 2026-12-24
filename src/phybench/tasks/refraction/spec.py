"""Declarative contract for optical refraction and dispersion."""

from phybench.core.task import TaskSpec, TrackSpec


TASK = TaskSpec(
    id="refraction",
    title="Refractive Index and Dispersion Identification in Optical Media",
    summary="Design ray-angle and wavelength interventions to identify an unknown transparent medium.",
    stage_path="assets/refraction/layouts/refraction_scene_layout.usda",
    assets_dir="assets/refraction",
    benchmark_dir="src/phybench/tasks/refraction",
    config_dir="src/phybench/tasks/refraction/configs",
    evaluator="phybench.tasks.refraction.evaluator:evaluate_episode",
    tracks=(
        TrackSpec(
            id="cli",
            title="Numerical Observation Track",
            runner="src/phybench/robot_free/runner.py",
            description="Fit incident and transmitted ray coordinates without rendering.",
            rendered=False,
            candidate_template="src/phybench/tasks/refraction/starters/cli/starter/solution.py",
            required_artifacts=("result.json", "full_result.json", "transcript.jsonl", "dashboard.html"),
        ),
        TrackSpec(
            id="visual",
            title="Visual Observation Track",
            runner="deploy/agent-studio/start.sh",
            description="Read a calibrated protractor and colored ray path from Isaac RGB observations.",
            rendered=True,
            candidate_template="src/phybench/tasks/refraction/starters/visual/starter.py",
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
        "version": '7.7',
        'scientific_answer_protocol': 'autonomous-response-model-v1',
        'observation_review_protocol': 'required-scientific-review-v1', "evaluation_protocol": "scientific-result-only-v1",

        "condition_protocol": "law-observation-2x2-v1",
        "user_arithmetic_protocol": "bounded-user-arithmetic-v1",
        "public_precision_policy": "hidden-evaluation-precision-v1",
        "difficulties": ("L1", "L2", "L3", "L4"),
        "wavelengths_nm": (450, 532, 650),
        "instruments": ("protractor, smallest division 2 degrees",),
    },
)
