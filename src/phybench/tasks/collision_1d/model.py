"""Deterministic analytic robot-free laboratory for one-dimensional collisions."""
from __future__ import annotations
import hashlib
import json
import math
import os
from pathlib import Path
from typing import Any
import numpy as np
from phybench.agent.protocol import ToolResult
from phybench.robot_free.lab import RobotFreeLab
from .config import load_collision_config
from .design import public_design_requirements
from .contract import INSTRUMENT_CONTRACT
from phybench.core.outcomes import OutcomeLabMixin
from phybench.core.prospective import ProspectiveLab
import uuid
DIFFICULTIES = ('L1', 'L2', 'L3', 'L4')

def _difficulty(value: str | None) -> str:
    level = str(value or os.environ.get('PHYBENCH_COLLISION_DIFFICULTY', 'L1')).strip().upper()
    if level not in DIFFICULTIES:
        raise ValueError(f'unknown collision difficulty: {level}')
    return level

class CollisionRobotFreeLab(ProspectiveLab, OutcomeLabMixin, RobotFreeLab):
    visual_only = False
    'Public instrument API backed by a private deterministic analytic model.'
    task_id = 'collision_1d'

    def __init__(self, *, seed: int, output_dir: str | Path, difficulty: str | None=None, config_path: str | Path | None=None):
        super().__init__(seed=seed, output_dir=output_dir)
        self._config, self._config_hash = load_collision_config(config_path)
        self._difficulty = _difficulty(difficulty)
        self._rng = np.random.default_rng(np.random.SeedSequence([int(seed), 12587293]))
        self._scenario_rng = np.random.default_rng(np.random.SeedSequence([int(seed), 12587293, 81]))
        scenario = self._config['scenario_generation']
        self._e0 = float(self._scenario_rng.uniform(*scenario['restitution_mean_range']))
        self._a_drag = float(self._scenario_rng.uniform(0.004, 0.016))
        if self._difficulty in ('L3', 'L4'):
            self._external_impulse = float(self._scenario_rng.uniform(*scenario['external_impulse_magnitude_range_n_s']))
            self._external_impulse *= -1.0 if bool(self._scenario_rng.integers(0, 2)) else 1.0
        else:
            self._external_impulse = 0.0
        self._display_rng = np.random.default_rng(np.random.SeedSequence([int(seed), 12587293, 3349]))
        self._episode = uuid.uuid4().hex[:12]
        self._evidence_receipts = set()
        self._anomaly_trial = int(self._display_rng.integers(0, 3))
        self._anomaly_vehicle = str(self._display_rng.choice(['A', 'B']))
        self._complete_trials = 0
        self._mass_calibrations: list[dict[str, Any]] = []
        self._coast_calibrations: list[dict[str, Any]] = []
        self._trials: list[dict[str, Any]] = []
        self._trial_truth: list[dict[str, Any]] = []
        self._configured: dict[str, Any] | None = None
        self._anomaly_event_id: str | None = None
        self._scenario_id = hashlib.sha256(json.dumps({'version': scenario['version'], 'seed': int(seed), 'law_axis': 'unknown' if self._difficulty in ('L3', 'L4') else 'known'}, sort_keys=True, separators=(',', ':')).encode('utf-8')).hexdigest()

    @staticmethod
    def _finite(value: Any) -> float | None:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return None
        try:
            value = float(value)
        except (TypeError, ValueError, OverflowError):
            return None
        return value if math.isfinite(value) else None

    def _error(self, name: str, message: str):
        return self._result(name, ToolResult(False, message, {'error_class': 'agent_error'}))

    def _submission_requirements(self) -> dict[str, Any]:
        return public_design_requirements(self._config)

    def help(self):
        self._call('help', {})
        return self._result('help', ToolResult(True, 'available collision experiment tools', {'tools': ['state_hypothesis', 'calibrate_mass', 'run_coast_calibration', 'configure_collision', 'run_collision', 'submit'], 'allowed_masses_g': [int(round(value * 1000)) for value in self._config['allowed_masses_kg']], 'velocity_range_m_s': list(self._config['velocity_range_m_s']), 'relative_speed_range_m_s': list(self._config['relative_speed_range_m_s']), 'gate_spacing_m': self._config['measurement']['gate_spacing_m'], 'timestamp_noise_std_s': self._config['measurement']['timestamp_noise_std_s'], 'mass_calibration_noise_std_kg': self._config['measurement']['mass_calibration_noise_std_kg'], 'restitution_jitter_std': self._config['measurement']['restitution_jitter_std'], 'measurement_source': 'signed double-photogate timestamps', 'instrument_contract': INSTRUMENT_CONTRACT, 'submission_requirements': self._submission_requirements(), 'robot_present': False, 'numeric_truth_available': False}))

    def calibrate_mass(self, mass_g: int):
        if any((self._finite(value) is None for value in (mass_g,))):
            self._call('calibrate_mass', {})
            return self._error('calibrate_mass', 'Instrument settings must be finite numbers')
        if not float(mass_g).is_integer():
            self._call('calibrate_mass', {})
            return self._error('calibrate_mass', 'Select a supported integer mass in grams')
        args = {'mass_g': int(mass_g)}
        self._call('calibrate_mass', args)
        allowed = {int(round(value * 1000)) for value in self._config['allowed_masses_kg']}
        if args['mass_g'] not in allowed:
            return self._error('calibrate_mass', 'unsupported mass')
        measured = float(args['mass_g'] / 1000.0 + 0.0)
        measured = round(round(measured / 0.001) * 0.001, 3)
        row = {'reading_id': f'{self._episode}-m{len(self._mass_calibrations)}', 'mass_g': args['mass_g'], 'measured_mass_kg': measured, 'uncertainty_kg': self._config['measurement']['mass_calibration_noise_std_kg']}
        self._mass_calibrations.append(row)
        return self._result('calibrate_mass', ToolResult(True, 'mass calibration recorded', row))

    def run_coast_calibration(self, mass_g: int, initial_velocity_m_s: float, duration_s: float=2.0):
        if any((self._finite(value) is None for value in (mass_g, initial_velocity_m_s, duration_s))):
            self._call('run_coast_calibration', {})
            return self._error('run_coast_calibration', 'Instrument settings must be finite numbers')
        if not float(mass_g).is_integer():
            self._call('run_coast_calibration', {})
            return self._error('run_coast_calibration', 'Select a supported integer mass in grams')
        args = {'mass_g': int(mass_g), 'initial_velocity_m_s': float(initial_velocity_m_s), 'duration_s': float(duration_s)}
        self._call('run_coast_calibration', args)
        if args['mass_g'] not in {int(round(value * 1000)) for value in self._config['allowed_masses_kg']}:
            return self._error('run_coast_calibration', 'mass must be calibrated and supported')
        if not any((int(row['mass_g']) == args['mass_g'] for row in self._mass_calibrations)):
            return self._error('run_coast_calibration', 'calibrate this mass first')
        if not -0.8 <= args['initial_velocity_m_s'] <= 0.8 or abs(args['initial_velocity_m_s']) < 0.15:
            return self._error('run_coast_calibration', 'initial velocity must be in 0.15-0.80 m/s with a signed direction')
        if not 0.5 <= args['duration_s'] <= 5.0:
            return self._error('run_coast_calibration', 'duration must be between 0.5 and 5 seconds')
        direction = 1.0 if args['initial_velocity_m_s'] > 0 else -1.0
        times = np.linspace(0.0, args['duration_s'], 12)
        velocities = args['initial_velocity_m_s'] - direction * self._a_drag * times
        sigma_v = np.maximum(0.0005, np.abs(velocities) ** 2 * math.sqrt(2.0) * float(self._config['measurement']['timestamp_noise_std_s']) / float(self._config['measurement']['gate_spacing_m']))
        noisy = velocities + 0.0
        row = {'calibration_id': f'{self._episode}-c{len(self._coast_calibrations)}', 'mass_g': args['mass_g'], 'initial_velocity_m_s': args['initial_velocity_m_s'], 'duration_s': args['duration_s'], 'samples': [{'t_s': float(time), 'velocity_m_s': round(round(float(velocity) / 0.005) * 0.005, 3)} for time, velocity in zip(times, noisy)]}
        self._coast_calibrations.append(row)
        return self._result('run_coast_calibration', ToolResult(True, 'coast calibration sampled', row))

    def configure_collision(self, mass_a_g: int, mass_b_g: int, velocity_a_m_s: float, velocity_b_m_s: float):
        if any((self._finite(value) is None for value in (mass_a_g, mass_b_g, velocity_a_m_s, velocity_b_m_s))):
            self._call('configure_collision', {})
            return self._error('configure_collision', 'Instrument settings must be finite numbers')
        if not float(mass_a_g).is_integer():
            self._call('configure_collision', {})
            return self._error('configure_collision', 'Select a supported integer mass in grams')
        if not float(mass_b_g).is_integer():
            self._call('configure_collision', {})
            return self._error('configure_collision', 'Select a supported integer mass in grams')
        args = {'mass_a_g': int(mass_a_g), 'mass_b_g': int(mass_b_g), 'velocity_a_m_s': float(velocity_a_m_s), 'velocity_b_m_s': float(velocity_b_m_s)}
        self._call('configure_collision', args)
        allowed = {int(round(value * 1000)) for value in self._config['allowed_masses_kg']}
        if args['mass_a_g'] not in allowed or args['mass_b_g'] not in allowed:
            return self._error('configure_collision', 'unsupported mass combination')
        if not all((-0.8 <= args[key] <= 0.8 for key in ('velocity_a_m_s', 'velocity_b_m_s'))):
            return self._error('configure_collision', 'velocity must be within -0.80 to 0.80 m/s')
        from decimal import Decimal
        approach = Decimal(str(args['velocity_a_m_s'])) - Decimal(str(args['velocity_b_m_s']))
        if not Decimal('0.25') <= approach <= Decimal('1.2'):
            return self._error('configure_collision', 'relative approach speed must be between 0.25 and 1.20 m/s')
        if not all((any((int(row['mass_g']) == args[key] for row in self._mass_calibrations)) for key in ('mass_a_g', 'mass_b_g'))):
            return self._error('configure_collision', 'calibrate both masses first')
        self._configured = args
        return self._result('configure_collision', ToolResult(True, 'collision condition configured', {**args, 'actuation': 'direct analytic condition'}))

    def _event(self, event_id, vehicle_id, gate_id, phase, contact_time, velocity):
        """Crossings of a 0.1 m station adjacent to the contact zone.

        The nearest beam is reached 20 ms before/after contact; integrate the
        constant signed drag over the entire baseline. No clamped velocities.
        A stationary cart or a cart stopping before beam 2 has no timing pair.
        """
        spacing = float(self._config['measurement']['gate_spacing_m'])
        a = self._a_drag
        speed = abs(velocity)
        row = {'event_id': event_id, 'vehicle_id': vehicle_id, 'gate_id': gate_id, 'phase': phase}
        if speed < 1e-12:
            return {**row, 'status': 'stationary', 'beam_times_s': [], 'beam_order': 'none'}
        offset = 0.02
        if phase == 'pre':
            near_speed = speed + a * offset
            dt = 2 * spacing / (near_speed + math.sqrt(near_speed ** 2 + 2 * a * spacing))
            first, second = (contact_time - offset - dt, contact_time - offset)
        else:
            near_speed = speed - a * offset
            if near_speed <= 0 or near_speed ** 2 <= 2 * a * spacing:
                return {**row, 'status': 'no_crossing', 'beam_times_s': [], 'beam_order': 'none'}
            dt = 2 * spacing / (near_speed + math.sqrt(near_speed ** 2 - 2 * a * spacing))
            first, second = (contact_time + offset, contact_time + offset + dt)
        sigma = float(self._config['measurement']['timestamp_noise_std_s'])
        first += float(0.0)
        second += float(0.0)
        return {**row, 'status': 'measured', 'beam_times_s': [first, second] if velocity > 0 else [second, first], 'beam_order': 'beam_1_then_beam_2' if velocity > 0 else 'beam_2_then_beam_1'}

    def run_collision(self):
        self._call('run_collision', {})
        if self._configured is None:
            return self._error('run_collision', 'configure a collision first')
        condition = dict(self._configured)
        mass_a = condition['mass_a_g'] / 1000.0
        mass_b = condition['mass_b_g'] / 1000.0
        total = mass_a + mass_b
        relative = condition['velocity_a_m_s'] - condition['velocity_b_m_s']
        jitter = float(0.0)
        restitution = self._e0 + jitter
        while not self._config['scenario_generation']['restitution_allowed_range'][0] <= restitution <= self._config['scenario_generation']['restitution_allowed_range'][1]:
            restitution = self._e0 + float(0.0)
        post_a = ((mass_a - restitution * mass_b) * condition['velocity_a_m_s'] + (1.0 + restitution) * mass_b * condition['velocity_b_m_s']) / total
        post_b = ((1.0 + restitution) * mass_a * condition['velocity_a_m_s'] + (mass_b - restitution * mass_a) * condition['velocity_b_m_s']) / total
        shift = self._external_impulse / total
        post_a += shift
        post_b += shift
        trial_id = len(self._trials)
        collision_time = 1.0 + trial_id * 0.25
        events = [self._event(f'{self._episode}-t{trial_id}-a-pre', 'A', 'A-pre', 'pre', collision_time, condition['velocity_a_m_s']), self._event(f'{self._episode}-t{trial_id}-b-pre', 'B', 'B-pre', 'pre', collision_time, condition['velocity_b_m_s']), self._event(f'{self._episode}-t{trial_id}-a-post', 'A', 'A-post', 'post', collision_time, post_a), self._event(f'{self._episode}-t{trial_id}-b-post', 'B', 'B-post', 'post', collision_time, post_b)]
        complete = all((e['status'] == 'measured' for e in events))
        anomaly_id = None
        if complete and self._difficulty in ('L2', 'L4') and (self._anomaly_event_id is None) and (self._complete_trials == self._anomaly_trial):
            index = 2 if self._anomaly_vehicle == 'A' else 3
            event = events[index]
            times = event['beam_times_s']
            spacing = float(self._config['measurement']['gate_spacing_m'])
            speed = spacing / abs(times[1] - times[0])
            early = min(times)
            late = early + spacing / (speed + float(self._display_rng.uniform(0.1, 0.14)))
            event['beam_times_s'] = [early, late] if times[1] > times[0] else [late, early]
            anomaly_id = event['event_id']
            self._anomaly_event_id = anomaly_id
        if complete:
            self._complete_trials += 1
        marker_time = collision_time + float(0.0)
        for event in events:
            event['beam_times_s'] = [round(value - marker_time, 6) for value in event.get('beam_times_s', [])]
        contact_offset = collision_time - marker_time
        marker_time = 0.0
        public = {'trial_id': trial_id, 'mass_a_g': condition['mass_a_g'], 'mass_b_g': condition['mass_b_g'], 'configured_velocity_a_m_s': condition['velocity_a_m_s'], 'configured_velocity_b_m_s': condition['velocity_b_m_s'], 'gate_spacing_m': self._config['measurement']['gate_spacing_m'], 'collision_marker': {'present': True, 'event_id': f'contact-{trial_id}', 'timestamp_s': marker_time}, 'events': events}
        self._trials.append(public)
        self._trial_truth.append({'trial_id': trial_id, 'collision_time_s': contact_offset, 'restitution': restitution, 'post_velocity_a_m_s': post_a, 'post_velocity_b_m_s': post_b, 'external_impulse_n_s': self._external_impulse, 'anomaly_event_id': anomaly_id})
        self._configured = None
        return self._result('run_collision', ToolResult(True, 'collision photogates sampled', public))

    def submit(self, **answer):
        from .evaluator import submission_problem
        problem = submission_problem(answer)
        if problem:
            self._call('submit', answer)
            return self._error('submit', problem)
        normalized = dict(answer)
        self._call('submit', normalized)
        model_family = str(normalized.get('model_family', ''))
        if model_family not in {'isolated_collision', 'fixed_external_impulse', 'inconclusive'}:
            return self._error('submit', 'unknown collision model family')
        for key in ('recovery_coefficient', 'external_impulse_n_s'):
            if key in normalized and normalized[key] is not None and (self._finite(normalized[key]) is None or abs(float(normalized[key])) > 10.0):
                return self._error('submit', 'submitted estimates must be finite')
        self._submitted_answer = normalized
        return self._result('submit', ToolResult(True, 'collision model submitted', normalized))

    def truth(self):
        return self.evaluation_truth()

    @property
    def difficulty(self) -> str:
        return self._difficulty

    def evaluation_evidence(self, answer: dict[str, Any] | None=None) -> dict[str, Any]:
        return {'trials': [dict(row) for row in self._trials], 'coast_calibrations': [dict(row) for row in self._coast_calibrations], 'mass_calibrations': [dict(row) for row in self._mass_calibrations], 'transcript': self.transcript, 'agentic_trace': {'hypotheses': self.hypotheses}, 'candidate_answer': answer or self.submitted_answer, 'tool_call_count': sum((row.get('type') == 'tool_call' for row in self.transcript)), 'config_hash': self._config_hash}

    def evaluation_truth(self) -> dict[str, Any]:
        return {'e0': self._e0, 'external_impulse_n_s': self._external_impulse, 'a_drag_m_s2': self._a_drag, 'anomaly_event_id': self._anomaly_event_id, 'trial_contact_times': {str(row['trial_id']): row['collision_time_s'] for row in self._trial_truth}, 'scenario_id': self._scenario_id}

    def export_episode(self) -> dict[str, Any]:
        episode = super().export_episode()
        episode.update({'evaluation_evidence': self.evaluation_evidence(), 'evaluation_ground_truth': self.evaluation_truth(), 'scenario_id': self._scenario_id})
        return episode
