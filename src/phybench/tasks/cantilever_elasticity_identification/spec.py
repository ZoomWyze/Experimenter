"""Declarative contract for the Cantilever elasticity and clamp compliance identification task."""

from phybench.core.task import TaskSpec, TrackSpec


TASK = TaskSpec(
    id="cantilever_elasticity_identification",
    title="Elastic Response Identification in Cantilever Beams",
    summary="Identify beam modulus and quantitative tip deflection across available geometry and load controls.",
    stage_path="assets/cantilever_elasticity_identification/layouts/cantilever_elasticity_identification_scene_layout.usda",
    assets_dir="assets/cantilever_elasticity_identification",
    benchmark_dir="src/phybench/tasks/cantilever_elasticity_identification",
    config_dir="src/phybench/tasks/cantilever_elasticity_identification/configs",
    evaluator="phybench.tasks.cantilever_elasticity_identification.evaluator:evaluate_episode",
    tracks=(
        TrackSpec(
            id="cli",
            title="Numerical Observation Track",
            runner="src/phybench/robot_free/runner.py",
            description="Event-linked caliper, length, load and dial readings returned by public tools.",
            rendered=False,
            candidate_template="src/phybench/tasks/cantilever_elasticity_identification/starters/cli/starter/solution.py",
            required_artifacts=("result.json", "full_result.json", "transcript.jsonl"),
        ),
        TrackSpec(
            id="visual",
            title="Visual Observation Track",
            runner="deploy/agent-studio/start.sh",
            description="Read the caliper, length scale, load cell and dial gauge from Isaac RGB observations.",
            rendered=True,
            candidate_template="src/phybench/tasks/cantilever_elasticity_identification/starters/visual/starter.py",
            required_artifacts=("result.json", "full_result.json", "transcript.jsonl", "trajectory.jsonl"),
        ),
    ),
    metadata={
        "robot_present": False,
        "task_type": "identification",
        "version": '4.7',
        'observation_review_protocol': 'required-scientific-review-v1', 'scientific_answer_protocol':'autonomous-response-model-v1', "evaluation_protocol": "scientific-result-only-v1",

        "condition_protocol": "law-observation-2x2-v1",
        "user_arithmetic_protocol": "bounded-user-arithmetic-v1",
        "public_precision_policy": "hidden-evaluation-precision-v1",
        "difficulties": ("L1", "L2", "L3", "L4"),
    },
)
