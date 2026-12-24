"""Standard AI4S-Experimenter factories and explicitly privileged scripted reference."""
from .model import FrictionRobotFreeLab
from .visual_lab import FrictionVisualLab
from .adapter import Compatibility
from .evaluator import evaluate_episode

# Replay the acquired motion window, keeping all attached parts on the carrier.
DEMO_SHOTS = {
    "set_angle": ("inclination_dial",),
    "observe_angle": ("inclination_dial",),
    "observe_motion": {"view": "overview", "fps": 30, "play_fps": 15, "seconds": "trajectory"},
    "release_block": ("overview", "stroboscopic_motion"),
    "wait_until_stable": ("overview", "stroboscopic_motion"),
}

class NumericLab(Compatibility, FrictionRobotFreeLab):
    def private_measurement_targets(self):
        from .measurement_targets import private_measurement_targets
        return private_measurement_targets(self)

    pass

class VisualLab(Compatibility, FrictionVisualLab):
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
    mapping = {'read_angle': ('observe_angle', 'angle'), 'check_motion': ('observe_motion', 'static'), 'read_motion_window': ('observe_motion', 'motion')}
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

def reference_solve(lab, *, alternative=False):
    from .reference_agent import reference_solve as solve
    return solve(_ReferenceView(lab) if getattr(lab, 'visual_only', False) else lab, alternative=alternative)


# Current developer reference: fitted displays, current public final submission.
from phybench.robot_free.current_reference import current_reference as _current_reference
reference_solve = _current_reference(reference_solve)
