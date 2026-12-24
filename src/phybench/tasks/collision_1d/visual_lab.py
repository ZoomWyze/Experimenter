"""Isaac-only observation requests; all measurements are acquired by model.py."""
from phybench.agent.protocol import ToolResult
from .model import CollisionRobotFreeLab

class CollisionVisualLab(CollisionRobotFreeLab):
    visual_only = True
    views = ("overview", "mass", "coast", "photogates")
    tools = ("help", "state_hypothesis", "calibrate_mass", "run_coast_calibration", "configure_collision", "run_collision", "observe", "submit")

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._delivered_images = set()
        self._model_frame_ids = set()
        self._visually_observed_trials = set()

    def on_capture_succeeded(self, name, arguments, observation):
        """Build receipts; ProspectiveLab withholds them until model consumption."""
        view = {"calibrate_mass": "mass", "run_coast_calibration": "coast",
                "run_collision": "photogates"}.get(name, arguments.get("view"))
        images = []
        if observation.get("image_path"):
            images.append((view, str(observation["image_path"])))
        for frame in observation.get("frames") or []:
            if isinstance(frame, dict) and frame.get("image_path"):
                images.append((frame.get("view", view), str(frame["image_path"])))
        for delivered_view, path in images:
            records = self._instrument_records().get(delivered_view, [])
            if records:
                self._mark_record(delivered_view, records[-1])

    def evaluation_evidence(self, answer=None):
        evidence = super().evaluation_evidence(answer)
        evidence.update(measurement_source="Isaac RGB instrument views",
                        visual_observation_count=len(self._evidence_receipts),
                        visually_observed_trial_ids=[r['trial_id'] for r in self.obtained_records()['trials']])
        return evidence

    def calibrate_mass(self, mass_g):
        return self._capture("calibrate_mass", super().calibrate_mass(mass_g), "mass", "mass")

    def run_coast_calibration(self, mass_g, initial_velocity_m_s, duration_s=2.):
        return self._capture("run_coast_calibration", super().run_coast_calibration(mass_g, initial_velocity_m_s, duration_s), "coast", "coast")

    def run_collision(self):
        return self._capture("run_collision", super().run_collision(), "photogates", "photogates")

    def _capture(self, name, result, view, instrument):
        self._transcript[-2]["name"] = name
        self._transcript[-1]["name"] = name
        if not result.get("success"):
            return result
        record = self._instrument_records()[instrument][-1]
        identity = record.get("reading_id", record.get("calibration_id", record.get("trial_id", len(self._static_observations)-1 if hasattr(self, "_static_observations") else 0)))
        observation = {"camera": view, "reading_id": identity, "trial_id": record.get("trial_id")}
        if instrument == "photogates":
            observation["readings"] = [
                {
                    "row_index": index,
                    "event_id": event["event_id"],
                    "vehicle_id": event["vehicle_id"],
                    "phase": event["phase"],
                    "quantity": "beam_times_s",
                }
                for index, event in enumerate(record["events"], start=1)
            ]
        public = {"success": True, "message": "Instrument ready for observation", "observation": observation}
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
        self._transcript[-1].update(result)
        return result
