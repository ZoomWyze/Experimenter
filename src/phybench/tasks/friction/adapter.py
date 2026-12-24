"""Current-episode display identity, delivery receipts and public controls."""
import copy
import json
from pathlib import Path
from phybench.agent.protocol import ToolResult
from phybench.core.outcomes import OutcomeLabMixin
from phybench.robot_free.evidence_receipts import received, mark, delivered_views
from .contract import evidence_requirements, SUBMISSION_CONTRACT, HELP

class Compatibility(OutcomeLabMixin):
    def state_hypothesis(self, statement, prediction=""):
        self._call('state_hypothesis', dict(statement=statement, prediction=prediction))
        if not isinstance(statement, str) or not statement.strip() or not isinstance(prediction, str):
            return self._error('state_hypothesis', 'statement must be nonempty text; prediction must be text')
        if prediction.strip().startswith('{'):
            try:
                value = json.loads(prediction)
                from .validation import prepare
                prepare(self, value)
            except (ValueError, TypeError, KeyError) as error:
                return self._error('state_hypothesis', str(error))
        self._hypotheses.append(dict(statement=statement, prediction=prediction, sequence=self._sequence + 1))
        return self._result('state_hypothesis', ToolResult(True, 'Notebook entry recorded', {}))

    def _result(self, name, result):
        if result.success:
            if name in {"set_mass", "set_angle", "hold_position", "release_block"}:
                self._scene_motion = None
            elif name == "read_motion_window" and self._trials:
                self._scene_motion = self._trials[-1]
                if not hasattr(self, "_motion_sequences"):
                    self._motion_sequences = {}
                self._motion_sequences.setdefault(self._trials[-1]["trial_id"], self._sequence + 1)
            elif name == "read_static_motion" and self._static_observations:
                self._scene_motion = self._static_observations[-1]
        # Public instrument records never include internal state names or filesystem paths.
        observation = dict(result.observation or {})
        for key in ("state", "actuation", "hidden_truth_available", "numeric_truth_available"):
            observation.pop(key, None)
        if getattr(self, "visual_only", False):
            observation.pop("motion_started", None)
        return super()._result(name, ToolResult(result.success, result.message, observation))

    def _submission_requirements(self):
        return SUBMISSION_CONTRACT

    def public_setup(self):
        return dict(allowed_masses_g=list(self._allowed_masses_g), angle_range_deg=[0.,45.],
            instrument_help=HELP, submission_contract=SUBMISSION_CONTRACT, maximum_tool_requests=200,
            evidence_requirements=evidence_requirements(self._config), motion_samples=10,
            units=dict(angle='deg', mass='g', position='m', time='s'))

    def read_static_motion(self):
        return super().check_motion()

    def _instrument_records(self):
        return dict(angle=self._angle_readings, static=self._static_observations, motion=self._trials)

    @staticmethod
    def raw_rows(instrument, row):
        if instrument=='angle':
            return [dict(instrument='angle', reading_id=row['reading_id'], value=row['angle_deg'], unit='deg')]
        if instrument=='static':
            return [dict(instrument='static', reading_id=row['reading_id'], value=int(row['moving']), unit='boolean')]
        return [dict(instrument=kind, reading_id=f"{row['trial_id']}:{suffix}{index}", value=value, unit=unit)
            for kind,suffix,unit,values in (('motion','x','m',row['position_m']),('time','t','s',row['t_s']))
            for index,value in enumerate(values)]

    def displayed_measurements(self):
        return [raw for instrument, records in self._instrument_records().items() for row in records for raw in self.raw_rows(instrument,row)]

    def reference_observation(self, instrument):
        """Privileged display oracle: no claim of RTX or pixel recognition."""
        self._display_oracle=True
        row=self._instrument_records()[instrument][-1]
        mark(self,[r['reading_id'] for r in self.raw_rows(instrument,row)])
        return copy.deepcopy(row)

    def reference_measurements(self):
        self._display_oracle=True
        rows=self.displayed_measurements();mark(self,[r['reading_id'] for r in rows])
        return copy.deepcopy(rows)

    def _visible_ids(self, views):
        mapping=dict(inclination_dial='angle', static_motion='static', stroboscopic_motion='motion')
        return [r['reading_id'] for view,instrument in mapping.items() if view in views
            for row in self._instrument_records()[instrument][-1:] for r in self.raw_rows(instrument,row)]

    def on_capture_succeeded(self,name,arguments,observation):
        mark(self,self._visible_ids(delivered_views(observation)))

    def on_capture_prepared(self,name,arguments,observation):
        frames=[observation]+list(observation.get('frames',[]))
        self._prepared_capture=(name,copy.deepcopy(arguments),[
            (str(Path(f['image_path']).resolve()),self._visible_ids({f.get('view') or f.get('camera')}))
            for f in frames if isinstance(f,dict) and f.get('image_path')])

    def on_model_images_selected(self,name,arguments,selected_images):
        pending=getattr(self,'_prepared_capture',None);self._prepared_capture=None
        if pending is None or pending[0]!=name or pending[1]!=arguments:return
        selected={str(Path(f['image_path']).resolve()) for f in selected_images if f.get('image_path')}
        if not hasattr(self,'_queued_visual_receipts'):self._queued_visual_receipts=set()
        self._queued_visual_receipts.update(rid for path,ids in pending[2] if path in selected for rid in ids)

    def on_model_inputs_delivered(self):
        mark(self,getattr(self,'_queued_visual_receipts',set()));self._queued_visual_receipts=set()

    def scene_state(self):
        state = {"mass_g": self._mass_g, "angle_deg": self._angle_deg,
                 "apparatus_state": self._status, "position_m": 0.0, "instruments": {}}
        if self._angle_readings:
            state["instruments"]["inclination_dial"] = self._angle_readings[-1]
        if self._static_observations:
            state["instruments"]["static_motion"] = self._static_observations[-1]
        if self._trials:
            state["instruments"]["stroboscopic_motion"] = self._trials[-1]
        motion = getattr(self, "_scene_motion", None)
        if motion:
            state["position_m"] = motion["position_m"][-1]
            state["trajectory_t_s"] = motion["t_s"]
            state["trajectory_position_m"] = motion["position_m"]
            state["apparatus_state"] = "observed"
        return copy.deepcopy(state)
