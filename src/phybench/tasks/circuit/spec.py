"""Declarative contract for the EMF / internal-resistance task."""

from phybench.core.task import TaskSpec, TrackSpec


TASK = TaskSpec(
    id="circuit",
    title="Cell EMF and Internal Resistance Identification from Voltage-Current Measurements",
    summary=(
        "Vary a rheostat, close and open a knife switch, read an analog voltmeter and ammeter, "
        "and determine a dry cell's EMF and internal resistance."
    ),
    stage_path="assets/circuit/layouts/circuit_scene_layout.usda",
    assets_dir="assets/circuit",
    benchmark_dir="src/phybench/tasks/circuit",
    config_dir="src/phybench/tasks/circuit/configs",
    evaluator="phybench.tasks.circuit.evaluator:evaluate_episode",
    tracks=(
        TrackSpec(
            id="cli",
            title="Numerical Observation Track",
            runner="src/phybench/robot_free/runner.py",
            description="Set the rheostat and switch, read numeric voltmeter and ammeter values.",
            rendered=False,
            candidate_template="src/phybench/tasks/circuit/starters/cli/starter/solution.py",
            required_artifacts=("result.json", "full_result.json", "transcript.jsonl"),
        ),
        TrackSpec(
            id="visual",
            title="Visual Observation Track",
            runner="deploy/agent-studio/start.sh",
            description="Read the needles of the analog voltmeter and ammeter from Isaac RGB observations.",
            rendered=True,
            candidate_template="src/phybench/tasks/circuit/starters/visual/starter.py",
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
        "version": '5.8',
        'scientific_answer_protocol': 'autonomous-response-model-v1',
        'observation_review_protocol': 'required-scientific-review-v1', "evaluation_protocol": "scientific-result-only-v1",

        "condition_protocol": "law-observation-2x2-v1",
        "user_arithmetic_protocol": "bounded-user-arithmetic-v1",
        "public_precision_policy": "hidden-evaluation-precision-v1",
        "difficulties": ("L1", "L2", "L3", "L4"),
        "instruments": ("analog voltmeter 0-3 V", "analog ammeter 0-0.6 A"),
    },
)
