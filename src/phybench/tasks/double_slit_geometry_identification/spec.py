"""Declarative contract for the Double-Slit Separation, Slit Width, and Missing-Order Identification task."""

from phybench.core.task import TaskSpec, TrackSpec


TASK = TaskSpec(
    id="double_slit_geometry_identification",
    title="Geometric Parameter and Missing-Order Identification in Double-Slit Interference",
    summary="Identify double-slit separation, slit width, and missing orders from multi-condition patterns.",
    stage_path="assets/double_slit_geometry_identification/layouts/double_slit_geometry_identification_scene_layout.usda",
    assets_dir="assets/double_slit_geometry_identification",
    benchmark_dir="src/phybench/tasks/double_slit_geometry_identification",
    config_dir="src/phybench/tasks/double_slit_geometry_identification/configs",
    evaluator="phybench.tasks.double_slit_geometry_identification.evaluator:evaluate_episode",
    tracks=(
        TrackSpec(
            id="cli",
            title="Numerical Observation Track",
            runner="src/phybench/robot_free/runner.py",
            description="Measure fringe positions and detector intensity across wavelength and screen distance.",
            rendered=False,
            candidate_template="src/phybench/tasks/double_slit_geometry_identification/starters/cli/starter/solution.py",
            required_artifacts=("result.json", "full_result.json", "transcript.jsonl"),
        ),
        TrackSpec(
            id="visual",
            title="Visual Observation Track",
            runner="deploy/agent-studio/start.sh",
            description="Read wavelength, the marked screen distance, and the live interference-envelope plot in Isaac RTX.",
            rendered=True,
            candidate_template="src/phybench/tasks/double_slit_geometry_identification/starters/visual/starter.py",
            required_artifacts=("result.json", "full_result.json", "transcript.jsonl", "trajectory.jsonl"),
        ),
    ),
    metadata={
        "robot_present": False,
        "task_type": "identification",
        "version": '5.7', "review_receipt_identifiers": ('event_id',),
        'scientific_answer_protocol': 'autonomous-response-model-v1',
        'observation_review_protocol': 'required-scientific-review-v1', "evaluation_protocol": "scientific-result-only-v1",

        "condition_protocol": "law-observation-2x2-v1",
        "user_arithmetic_protocol": "bounded-user-arithmetic-v1",
        "public_precision_policy": "hidden-evaluation-precision-v1",
        "difficulties": ("L1", "L2", "L3", "L4"),
        "instruments": ("screen scale, 0.2 mm division", "photodiode display, 0.001 relative-intensity division"),
    },
)
