"""Declarative contract for the buffer-preparation task."""

from phybench.core.task import TaskSpec, TrackSpec


TASK = TaskSpec(
    id="buffer_prep",
    title="Acetate Buffer Preparation at a Target pH",
    summary=(
        "Add standardized NaOH to an acetic-acid aliquot while reading the burette and the pH meter, "
        "submit a real finished beaker within the target pH window."
    ),
    # The bench, glassware and instruments are the titration assets; only the acid label differs.
    stage_path="assets/buffer_prep/layouts/buffer_prep_scene_layout.usda",
    assets_dir="assets/buffer_prep",
    benchmark_dir="src/phybench/tasks/buffer_prep",
    config_dir="src/phybench/tasks/buffer_prep/configs",
    evaluator="phybench.tasks.buffer_prep.evaluator:evaluate_episode",
    tracks=(
        TrackSpec(
            id="cli",
            title="Numerical Observation Track",
            runner="src/phybench/robot_free/runner.py",
            description="Dispense NaOH and read numeric burette and pH-meter values.",
            rendered=False,
            candidate_template="src/phybench/tasks/buffer_prep/starters/cli/starter/solution.py",
            required_artifacts=("result.json", "full_result.json", "transcript.jsonl"),
        ),
        TrackSpec(
            id="visual",
            title="Visual Observation Track",
            runner="deploy/agent-studio/start.sh",
            description="Read the burette meniscus and the pH-meter LCD from Isaac RGB observations.",
            rendered=True,
            candidate_template="src/phybench/tasks/buffer_prep/starters/visual/starter.py",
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
        "task_type": "preparation",
        "version": '7.10',
        'observation_review_protocol': 'required-scientific-review-v1', "evaluation_protocol": "scientific-result-only-v1",
        "condition_protocol": "law-observation-2x2-v1",
        "user_arithmetic_protocol": "bounded-user-arithmetic-v1",
        "public_precision_policy": "hidden-evaluation-precision-v1",
        "difficulties": ("L1", "L2", "L3", "L4"),
        "titrant": "NaOH 0.1000 mol/L",
        "acid": "acetic acid 0.1000 mol/L",
    },
)
