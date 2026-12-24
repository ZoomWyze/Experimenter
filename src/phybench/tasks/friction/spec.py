"""Declarative contract for the inclined-plane friction task.

This module intentionally contains only discoverable task metadata. Physics,
measurement noise, and hidden parameters belong to the lab/evaluator layers.
"""

from phybench.core.task import TaskSpec, TrackSpec


TASK = TaskSpec(
    id="friction",
    title="Static and Kinetic Friction Identification on an Inclined Plane",
    summary=(
        "Design static-threshold and dynamic-motion experiments to identify "
        "friction models, estimate mu_s/mu_k, and diagnose model failure."
    ),
    stage_path="assets/friction/layouts/friction_scene_layout.usda",
    assets_dir="assets/friction",
    benchmark_dir="src/phybench/tasks/friction",
    config_dir="src/phybench/tasks/friction/configs",
    evaluator="phybench.tasks.friction.evaluator:evaluate_episode",
    tracks=(
        TrackSpec(
            id="cli",
            title="Numerical Observation Track",
            runner="src/phybench/robot_free/runner.py",
            description=(
                "Structured numerical tools for threshold search, motion sampling, "
                "regression, and model selection; no robot or renderer."
            ),
            rendered=False,
            candidate_template="src/phybench/tasks/friction/starters/cli/starter/solution.py",
            required_artifacts=("result.json", "full_result.json", "transcript.jsonl", "dashboard.html"),
        ),
        TrackSpec(
            id="visual",
            title="Visual Observation Track",
            runner="deploy/agent-studio/start.sh",
            description=(
                "Isaac RGB instrument observations of angle, position, and motion; "
                "numeric truth remains private to the evaluator."
            ),
            rendered=True,
            candidate_template="src/phybench/tasks/friction/starters/visual/starter.py",
            required_artifacts=(
                "result.json", "full_result.json", "transcript.jsonl", "trajectory.jsonl",
                "trajectory_manifest.json", "agent_input.json", "dashboard.html", "replay.html",
            ),
        ),
    ),
    metadata={
        "difficulties": ("L1", "L2", "L3", "L4"),
        "version": '4.7', "task_type": "identification",
        "task_version": "friction-2.0",
        "asset_version": "friction-assets-2.0",
        'observation_review_protocol': 'required-scientific-review-v1', 'scientific_answer_protocol': 'autonomous-response-model-v1', "evaluation_protocol": "scientific-result-only-v1",

        "condition_protocol": "law-observation-2x2-v1",
        "user_arithmetic_protocol": "bounded-user-arithmetic-v1",
        "public_precision_policy": "hidden-evaluation-precision-v1",
        "benchmark_type": "agentic_physics",
        "benchmark_goal": (
            "Test whether an agent actively acquires evidence, designs controlled "
            "experiments, forms and revises falsifiable hypotheses, and completes "
            "physics reasoning through function actions."
        ),
        "action_interface": "function",
        "evaluated_capabilities": (
            "active_evidence_acquisition",
            "controlled_experiment_design",
            "falsifiable_hypothesis",
            "hypothesis_revision",
            "visual_or_numeric_measurement",
            "model_identification",
            "physics_reasoning",
        ),
        "track_evidence_boundary": {
            "visual": "calibrated RGB images only; numeric environment truth is private",
            "cli": "finite noisy numeric instruments; no rendering or simulator truth",
        },
        "units": {
            "mass": "g", "angle": "deg", "position": "m", "velocity": "m/s",
            "acceleration": "m/s2", "gravity": "m/s2",
        },
        "allowed_masses_g": (50, 100, 200, 400),
        "angle_range_deg": (0.0, 45.0),
        "difficulty_levels": ("L1", "L2", "L3", "L4"),

        "public_tools": (
            "help", "state_hypothesis", "set_mass", "set_angle", "hold_position",
            "read_static_motion", "release_block", "wait_until_stable", "read_motion_window",
            "read_angle", "submit",
        ),
        "visual_tools": (
            "help", "state_hypothesis", "set_mass", "set_angle", "hold_position",
            "observe", "observe_angle", "observe_motion", "release_block",
            "wait_until_stable", "submit",
        ),
        "robot_present": False,
    },
)
