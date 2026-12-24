"""Declarative contract for the Carbon isotope pathway and recycling-flux identification task."""

from phybench.core.task import TaskSpec, TrackSpec


TASK = TaskSpec(
    id="isotope_flux_identification",
    title="Metabolic Pathway and Recycling Flux Identification by Carbon Isotope Tracing",
    summary="Infer hidden networks and continuous parameters from independent, calibrated observations.",
    stage_path="assets/isotope_flux_identification/layouts/isotope_flux_identification_scene_layout.usda",
    assets_dir="assets/isotope_flux_identification",
    benchmark_dir="src/phybench/tasks/isotope_flux_identification",
    config_dir="src/phybench/tasks/isotope_flux_identification/configs",
    evaluator="phybench.tasks.isotope_flux_identification.evaluator:evaluate_episode",
    tracks=(
        TrackSpec(
            id="cli",
            title="Numerical Observation Track",
            runner="src/phybench/robot_free/runner.py",
            description="TODO: numeric instrument readings returned by the public tools.",
            rendered=False,
            candidate_template="src/phybench/tasks/isotope_flux_identification/starters/cli/starter/solution.py",
            required_artifacts=("result.json", "full_result.json", "transcript.jsonl"),
        ),
        TrackSpec(
            id="visual",
            title="Visual Observation Track",
            runner="deploy/agent-studio/start.sh",
            description="Task-owned spectra and calibrated display events.",
            rendered=True,
            candidate_template="src/phybench/tasks/isotope_flux_identification/starters/visual/starter.py",
            required_artifacts=("result.json", "full_result.json", "transcript.jsonl", "trajectory.jsonl"),
        ),
    ),
    metadata={
        "user_arithmetic_protocol": "bounded-user-arithmetic-v1",
        "robot_present": False,
        "task_type": "identification",
        "version": '5.9', "review_receipt_identifiers": ('event_id',),
        'observation_review_protocol': 'required-scientific-review-v1', "evaluation_protocol": "scientific-result-only-v1",

        "scientific_answer_protocol": "autonomous-response-model-v1",
        "condition_protocol": "law-observation-2x2-v1",
        "public_precision_policy": "hidden-evaluation-precision-v1",
        "difficulties": ("L1", "L2", "L3", "L4"),
    },
)
