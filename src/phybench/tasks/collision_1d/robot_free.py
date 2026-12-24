"""Standard AI4S-Experimenter factories and explicitly privileged scripted reference."""
from .model import CollisionRobotFreeLab
from .visual_lab import CollisionVisualLab
from .adapter import Compatibility
from .evaluator import evaluate_episode

# The Isaac scene exposes replay hooks; the timed shot captures the approach,
# contact, and separation of both carts.
DEMO_SHOTS = {
    "calibrate_mass": ("mass",),
    "run_coast_calibration": ("overview", "coast"),
    "run_collision": {"view": "collision_replay", "fps": 30, "play_fps": 15, "seconds": 2.4},
}

class NumericLab(Compatibility, CollisionRobotFreeLab):
    def private_measurement_targets(self):
        from .measurement_targets import private_measurement_targets
        return private_measurement_targets(self)

    pass

class VisualLab(Compatibility, CollisionVisualLab):
    def private_measurement_targets(self):
        from .measurement_targets import private_measurement_targets
        return private_measurement_targets(self)

    pass

def create_lab(*, seed, output_dir, difficulty=None):
    return NumericLab(seed=seed, output_dir=output_dir, difficulty=difficulty)

def create_visual_lab(*, seed, output_dir, difficulty=None):
    return VisualLab(seed=seed, output_dir=output_dir, difficulty=difficulty)

class _ReferenceView:
    """Reference-only proxy: invokes real visual tools, then reads their display records.

    This verifies experiment/scoring logic, not pixel readability or RTX rendering.
    """
    mapping = {'calibrate_mass': ('calibrate_mass', 'mass'), 'run_coast_calibration': ('run_coast_calibration', 'coast'), 'run_collision': ('run_collision', 'photogates')}
    def __init__(self, lab):
        self.lab = lab
    def __getattr__(self, name):
        if name not in self.mapping:
            return getattr(self.lab, name)
        tool, instrument = self.mapping[name]
        def acquire(*args, **kwargs):
            result = getattr(self.lab, tool)(*args, **kwargs)
            if result.get("success"):
                return {"success": True, "observation": self.lab.reference_observation(instrument)}
            return result
        return acquire

def reference_solve(lab):
    from .reference_agent import solve as solve
    lab._reference_reporting = True
    try:
        return solve(_ReferenceView(lab) if getattr(lab, "visual_only", False) else lab)
    finally:
        lab._reference_reporting = False


# Current developer reference: fitted displays, current public final submission.
from phybench.robot_free.current_reference import current_reference as _current_reference
reference_solve = _current_reference(reference_solve)
