"""Isaac-only observation requests; all measurements are acquired by model.py."""
from phybench.agent.protocol import ToolResult
from .model import FrictionRobotFreeLab
from .contract import operation_protocol

class FrictionVisualLab(FrictionRobotFreeLab):
    visual_only = True
    views = ("overview", "inclination_dial", "static_motion", "stroboscopic_motion")
    tools = ("help", "state_hypothesis", "set_mass", "set_angle", "hold_position", "observe_angle", "observe_motion", "release_block", "wait_until_stable", "observe", "submit")

    def observe_angle(self):
        return self._capture("observe_angle", super().read_angle(), "inclination_dial", "angle")

    def observe_motion(self, duration_s=1.5, sample_hz=100.0):
        if self._status == "held":
            return self._capture("observe_motion", super().check_motion(), "static_motion", "static")
        return self._capture("observe_motion", super().read_motion_window(duration_s, sample_hz), "stroboscopic_motion", "motion")

    def read_angle(self):
        self._call("read_angle", {})
        return self._error("read_angle", "Use observe_angle for the instrument view")

    def read_motion_window(self, duration_s=1.5, sample_hz=100.):
        self._call("read_motion_window", {})
        return self._error("read_motion_window", "Use observe_motion for the instrument view")

    def check_motion(self):
        self._call("check_motion", {})
        return self._error("check_motion", "Use observe_motion for the instrument view")

    def _capture(self, name, result, view, instrument):
        self._transcript[-2]["name"] = name
        self._transcript[-1]["name"] = name
        if not result.get("success"):
            return result
        record = self._instrument_records()[instrument][-1]
        identity = record.get("reading_id", record.get("calibration_id", record.get("trial_id", len(self._static_observations)-1 if hasattr(self, "_static_observations") else 0)))
        public = {"success": True, "message": "Instrument ready for observation", "observation": {"camera": view, "reading_id": identity, "trial_id": record.get("trial_id")}}
        self._transcript[-2]["name"] = name
        self._transcript[-1].update(public)
        self._transcript[-1]["name"] = name
        return public

    def capture_request(self, name, arguments, result):
        if result.get("success") and result.get("observation", {}).get("camera"):
            return {"view": result["observation"]["camera"], "capture_mode": "single", "tag": "instrument"}
        return None

    def observe(self, view="overview"):
        self._call("observe", {"view": str(view)})
        if view not in self.views:
            return self._result("observe", ToolResult(False, "Unknown instrument view"))
        return self._result("observe", ToolResult(True, "Isaac observation requested", {"camera": view}))

    def help(self):
        result = super().help()
        result["observation"]["tools"] = list(self.tools)
        result["observation"]["views"] = list(self.views)
        result["observation"]["measurement_source"] = "Isaac RGB instrument views"
        result["observation"]["operation_protocol"] = operation_protocol(visual=True)
        self._transcript[-1].update(result)
        return result
