"""Declarative contract for the Powder lattice and symmetry identification task."""

from phybench.core.task import TaskSpec, TrackSpec


TASK = TaskSpec(
    id="powder_lattice_identification",
    title="Lattice Parameter and Symmetry Identification by Powder Diffraction",
    summary="Identify powder-lattice centering and cubic/tetragonal metric from calibrated peak families, then predict a held-out wavelength scan.",
    stage_path="assets/powder_lattice_identification/layouts/powder_lattice_identification_scene_layout.usda",
    assets_dir="assets/powder_lattice_identification",
    benchmark_dir="src/phybench/tasks/powder_lattice_identification",
    config_dir="src/phybench/tasks/powder_lattice_identification/configs",
    evaluator="phybench.tasks.powder_lattice_identification.evaluator:evaluate_episode",
    tracks=(
        TrackSpec(
            id="cli",
            title="Numerical Observation Track",
            runner="src/phybench/robot_free/runner.py",
            description="Control the diffractometer, infer zero offset and lattice metric from indexed peak centroids, retain required repeats and commit before the held-out wavelength measurement.",
            rendered=False,
            candidate_template="src/phybench/tasks/powder_lattice_identification/starters/cli/starter/solution.py",
            required_artifacts=("result.json", "full_result.json", "transcript.jsonl"),
        ),
        TrackSpec(
            id="visual",
            title="Visual Observation Track",
            runner="deploy/agent-studio/start.sh",
            description="Read the rendered standard and unknown powder peak displays across calibration, repeat, multi-angle scans and a committed held-out wavelength scan.",
            rendered=True,
            candidate_template="src/phybench/tasks/powder_lattice_identification/starters/visual/starter.py",
            required_artifacts=("result.json", "full_result.json", "transcript.jsonl", "trajectory.jsonl"),
        ),
    ),
    metadata={
        "robot_present": False,
        "task_type": "identification",
        "version": '5.7', "review_receipt_identifiers": ('event',),
        'scientific_answer_protocol': 'autonomous-response-model-v1',
        'observation_review_protocol': 'required-scientific-review-v1', "evaluation_protocol": "scientific-result-only-v1",

        "condition_protocol": "law-observation-2x2-v1",
        "user_arithmetic_protocol": "bounded-user-arithmetic-v1",
        "public_precision_policy": "hidden-evaluation-precision-v1",
        "difficulties": ("L1", "L2", "L3", "L4"),
    },
)
