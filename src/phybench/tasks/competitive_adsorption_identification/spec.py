"""Declarative contract for the Competitive adsorption and porous mass transfer identification task."""

from phybench.core.task import TaskSpec, TrackSpec


TASK = TaskSpec(
    id="competitive_adsorption_identification",
    title="Competitive Adsorption and Mass Transfer Identification in Packed Beds",
    summary="Identify shared-site competitive adsorption and packed-bed mass-transfer domains from pure/mixed feeds, flow contrasts and preserved-state desorption.",
    stage_path="assets/competitive_adsorption_identification/layouts/competitive_adsorption_identification_scene_layout.usda",
    assets_dir="assets/competitive_adsorption_identification",
    benchmark_dir="src/phybench/tasks/competitive_adsorption_identification",
    config_dir="src/phybench/tasks/competitive_adsorption_identification/configs",
    evaluator="phybench.tasks.competitive_adsorption_identification.evaluator:evaluate_episode",
    tracks=(
        TrackSpec(
            id="cli",
            title="Numerical Observation Track",
            runner="src/phybench/robot_free/runner.py",
            description="Operate fresh cartridges, binary feeds and flow; distinguish equilibrium competition from transport using complete breakthrough and retained-state desorption records, then predict a reserved mixture.",
            rendered=False,
            candidate_template="src/phybench/tasks/competitive_adsorption_identification/starters/cli/starter/solution.py",
            required_artifacts=("result.json", "full_result.json", "transcript.jsonl"),
        ),
        TrackSpec(
            id="visual",
            title="Visual Observation Track",
            runner="deploy/agent-studio/start.sh",
            description="Read both rendered effluent channels, pumps, feed conditions and cartridge history through independent adsorption, flow, repeat and desorption events.",
            rendered=True,
            candidate_template="src/phybench/tasks/competitive_adsorption_identification/starters/visual/starter.py",
            required_artifacts=("result.json", "full_result.json", "transcript.jsonl", "trajectory.jsonl"),
        ),
    ),
    metadata={
        "user_arithmetic_protocol": "bounded-user-arithmetic-v1",
        "robot_present": False,
        "task_type": "identification",
        "version": '5.9',
        'scientific_answer_protocol': 'autonomous-response-model-v1',
        'observation_review_protocol': 'required-scientific-review-v1', "evaluation_protocol": "scientific-result-only-v1",

        "condition_protocol": "law-observation-2x2-v1",
        "public_precision_policy": "hidden-evaluation-precision-v1",
        "difficulties": ("L1", "L2", "L3", "L4"),
    },
)
