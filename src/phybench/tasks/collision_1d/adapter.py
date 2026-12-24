"""Task-local integration with the shared AI4S-Experimenter protocols."""
import copy
from phybench.agent.protocol import ToolResult

class Compatibility:
    def state_hypothesis(self, statement, prediction=""):
        result = super().state_hypothesis(statement, prediction)
        if result.get("success"):
            self._hypotheses[-1]["sequence"] = self._sequence - 1
        return result

    def _result(self, name, result):
        # Public instrument records never include internal state names or filesystem paths.
        observation = dict(result.observation or {})
        for key in ("state", "actuation", "hidden_truth_available", "numeric_truth_available"):
            observation.pop(key, None)
        if getattr(self, "visual_only", False):
            observation.pop("motion_started", None)
        elif result.success:
            instrument = {"calibrate_mass":"mass", "run_coast_calibration":"coast", "run_collision":"photogates"}.get(name)
            if instrument:
                self._mark_record(instrument, observation)
        return super()._result(name, ToolResult(result.success, result.message, observation))

    def submit(self, measurements=None, **answer):
        saved = copy.deepcopy(measurements) if isinstance(measurements, list) else []
        if getattr(self, "_reference_reporting", False):
            saved = self.reference_measurements()
        result = super().submit(measurements=saved, **answer)
        if result.get("success"):
            self._submitted_answer["measurements"] = saved
            self._transcript[-2]["arguments"]["measurements"] = saved
            public = {"success": True, "message": "Answer recorded", "observation": {}}
            self._transcript[-1].update(public)
            return public
        return result

    def reference_measurements(self):
        """PRIVILEGED reference-only interface: acquired display records, never hidden truth."""
        return copy.deepcopy(self.displayed_measurements())

    def reference_observation(self, instrument):
        """PRIVILEGED reference-only interface, equivalent to reading the rendered instrument."""
        row = self._instrument_records()[instrument][-1]
        self._mark_record(instrument, row)
        return copy.deepcopy(row)

    def _mark_record(self, instrument, row):
        if instrument == "mass":
            self._evidence_receipts.add(row['reading_id'])
        elif instrument == "coast":
            self._evidence_receipts.add(row['calibration_id'])
        elif instrument == "photogates":
            self._evidence_receipts.update(e['event_id'] for e in row['events'])

    def obtained_records(self):
        return {
            'mass_calibrations':[r for r in self._mass_calibrations if r['reading_id'] in self._evidence_receipts],
            'coast_calibrations':[r for r in self._coast_calibrations if r['calibration_id'] in self._evidence_receipts],
            'trials':[r for r in self._trials if all(e['event_id'] in self._evidence_receipts for e in r['events'])]}

    def _submission_requirements(self):
        return super()._submission_requirements()

    def public_setup(self):
        return {"allowed_masses_g": [int(round(v*1000)) for v in self._config["allowed_masses_kg"]],
                "velocity_range_m_s": list(self._config["velocity_range_m_s"]),
                "relative_speed_range_m_s": list(self._config["relative_speed_range_m_s"]),
                "gate_spacing_m": self._config["measurement"]["gate_spacing_m"],
                "submission_requirements": self._submission_requirements()}

    def _instrument_records(self):
        return {"mass": self._mass_calibrations, "coast": self._coast_calibrations, "photogates": self._trials}

    def displayed_measurements(self):
        rows = []
        obtained = self.obtained_records()
        for row in obtained['mass_calibrations']:
            rows.append({"instrument": "mass", "reading_id": str(row["reading_id"]), "value": row["measured_mass_kg"], "unit": "kg"})
        for row in obtained['coast_calibrations']:
            for index, sample in enumerate(row["samples"]):
                rows.append({"instrument": "coast", "reading_id": f"{row['calibration_id']}:{index}", "value": sample["velocity_m_s"], "unit": "m/s"})
        for trial in obtained['trials']:
            for event in trial["events"]:
                for index, value in enumerate(event.get("beam_times_s", [])):
                    rows.append({"instrument": "photogates", "reading_id": f"{event['event_id']}:{index}", "value": value, "unit": "s"})
        return rows

    def scene_state(self):
        state = {"configured": self._configured, "instruments": {}}
        for instrument, records in self._instrument_records().items():
            if records:
                state["instruments"][instrument] = records[-1]
        if self._trials:
            trial = self._trials[-1]
            state["last_collision"] = {
                "mass_a_g": trial["mass_a_g"],
                "mass_b_g": trial["mass_b_g"],
                # Private renderer hint used only for the demonstration replay.
                "replay": {
                    "duration_s": 2.4, "contact_time_s": 1.2,
                    "velocity_a_m_s": trial["configured_velocity_a_m_s"],
                    "velocity_b_m_s": trial["configured_velocity_b_m_s"],
                    "post_velocity_a_m_s": self._trial_truth[-1]["post_velocity_a_m_s"],
                    "post_velocity_b_m_s": self._trial_truth[-1]["post_velocity_b_m_s"],
                },
            }
        # Replay kinematics stay on the private renderer channel, never tool results.
        return copy.deepcopy(state)
