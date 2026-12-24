"""Deterministic robot-free inclined-plane friction laboratory."""
from __future__ import annotations
from phybench.core.sparse_observation import sparse_fault
import copy
import hashlib
import json
import math
import os
import secrets
from pathlib import Path
from typing import Any
import numpy as np
from phybench.agent.protocol import ToolResult
from phybench.robot_free.lab import RobotFreeLab
from .config import load_friction_config
from .metrics import analyze_static_threshold
from .contract import evidence_requirements, operation_protocol, reading_tolerances, SUBMISSION_CONTRACT, HELP
FRICTION_DIFFICULTIES = ('L1', 'L2', 'L3', 'L4')
GRAVITY_M_S2 = 9.81
TRAVEL_LENGTH_M = 1.0

def seeded_hidden_parameters(seed: int, config: dict[str, Any], level: str='L1') -> dict[str, float]:
    """Generate a deterministic physical scenario independently of observation noise."""
    scenario = config['scenario_generation']
    rng = np.random.default_rng(np.random.SeedSequence([int(seed), 1179797827]))

    def sample(name: str) -> float:
        lower, upper = (float(value) for value in scenario[name])
        return float(rng.uniform(lower, upper))
    mu_s = sample('mu_s_range')
    return {'mu_s': mu_s, 'mu_k': mu_s * sample('mu_k_ratio_range'), 'mu_0': mu_s * sample('mu_0_ratio_range'), 'velocity_coefficient_s_per_m': sample('velocity_coefficient_s_per_m_range')}

def _difficulty(value: str | None) -> str:
    level = str(value or os.environ.get('PHYBENCH_FRICTION_DIFFICULTY', 'L1')).upper()
    if level not in FRICTION_DIFFICULTIES:
        raise ValueError(f'unknown friction difficulty: {level}')
    return level

class FrictionRobotFreeLab(RobotFreeLab):
    """Public experiment API backed by a private, seeded analytic simulation."""
    task_id = 'friction'
    visual_only = False

    def __init__(self, *, seed: int, output_dir: str | Path, difficulty: str | None=None, config_path: str | Path | None=None, hidden_parameters: dict[str, float] | None=None):
        super().__init__(seed=seed, output_dir=output_dir)
        self._episode = secrets.token_hex(4)
        self._evidence_receipts = set()
        self.predictions = []
        self._config, self._config_hash = load_friction_config(config_path)
        self._difficulty = _difficulty(difficulty)
        level_config = self._config['levels'][self._difficulty]
        self._allowed_masses_g = tuple((int(value) for value in self._config['allowed_masses_g']))
        self._min_angle_deg, self._max_angle_deg = (float(value) for value in self._config['angle_range_deg'])
        self._rng = np.random.default_rng(np.random.SeedSequence([int(seed), 1313818963]))
        generated = seeded_hidden_parameters(seed, self._config, self._difficulty)
        if hidden_parameters is None:
            overrides = {'mu_s': os.environ.get('PHYBENCH_HIDDEN_MU_S'), 'mu_k': os.environ.get('PHYBENCH_HIDDEN_MU_K'), 'mu_0': os.environ.get('PHYBENCH_HIDDEN_MU_0'), 'velocity_coefficient_s_per_m': os.environ.get('PHYBENCH_HIDDEN_FRICTION_C')}
            generated.update({key: float(value) for key, value in overrides.items() if value is not None})
        else:
            generated.update({key: float(value) for key, value in hidden_parameters.items()})
        self._mu_s = generated['mu_s']
        self._mu_k = generated['mu_k']
        self._mu_0 = generated['mu_0']
        self._velocity_c = generated['velocity_coefficient_s_per_m']
        hidden = (self._mu_s, self._mu_k, self._mu_0, self._velocity_c)
        if not all((math.isfinite(value) and value >= 0.0 for value in hidden)):
            raise ValueError('hidden friction parameters must be finite and non-negative')
        if not self._mu_k < self._mu_s or not self._mu_0 < self._mu_s:
            raise ValueError('hidden kinetic friction must be below static friction')
        hidden_values = {'mu_s': self._mu_s, 'mu_k': self._mu_k, 'mu_0': self._mu_0, 'velocity_coefficient_s_per_m': self._velocity_c}
        for name, value in hidden_values.items():
            lower, upper = self._config['hidden_parameter_ranges'][name]
            if not float(lower) <= value <= float(upper):
                raise ValueError(f'hidden friction parameter {name} is outside configured range')
        self._position_noise_m = float(level_config['position_noise_std_m'])
        self._angle_noise_deg = float(level_config['angle_noise_std_deg'])
        self._mass_g: int | None = None
        self._angle_deg: float | None = None
        self._status = 'idle'
        self._moving = False
        self._trials: list[dict[str, Any]] = []
        self._static_observations: list[dict[str, Any]] = []
        self._angle_readings: list[dict[str, Any]] = []
        scenario_payload = {'generator_version': self._config['scenario_generation']['version'], 'seed': int(seed), 'law_axis': 'unknown' if self._difficulty in ('L3', 'L4') else 'known', 'parameters': generated}
        canonical = json.dumps(scenario_payload, sort_keys=True, separators=(',', ':'))
        self._scenario_id = hashlib.sha256(canonical.encode('utf-8')).hexdigest()

    def _error(self, name: str, message: str, error_class: str='agent_error'):
        return self._result(name, ToolResult(False, message, {'error_class': error_class}))

    @staticmethod
    def _finite_number(value: Any) -> float | None:
        try:
            if type(value) not in (int, float):
                return None
            number = float(value)
        except (TypeError, ValueError, OverflowError):
            return None
        if not math.isfinite(number):
            return None
        return number

    def help(self) -> dict[str, Any]:
        self._call('help', {})
        return self._result('help', ToolResult(True, 'available friction laboratory tools', {'tools': ['state_hypothesis', 'set_mass', 'set_angle', 'hold_position', 'read_static_motion', 'release_block', 'wait_until_stable', 'read_motion_window', 'read_angle', 'submit'], 'track_length_m': TRAVEL_LENGTH_M, 'acquisition': 'Ends at requested duration or track end; use actual timestamps', 'operation_protocol': operation_protocol(), 'evidence_requirements': evidence_requirements(self._config), 'reading_tolerances': reading_tolerances(self._config, visual=getattr(self, 'visual_only', False)), 'allowed_masses_g': list(self._allowed_masses_g), 'angle_range_deg': [self._min_angle_deg, self._max_angle_deg], 'submission_contract': SUBMISSION_CONTRACT, 'instrument_help': HELP, 'static_friction_range': list(self._config['hidden_parameter_ranges']['mu_s']), 'units': {'mass': 'g', 'angle': 'deg', 'position': 'm', 'time': 's'}, 'robot_present': False, 'measurement_source': 'finite noisy numeric instrument windows', 'hidden_truth_available': False}))

    def set_mass(self, mass_g: int) -> dict[str, Any]:
        self._call('set_mass', {'mass_g': mass_g})
        number = self._finite_number(mass_g)
        if number is None:
            return self._error('set_mass', 'mass_g must be a finite number')
        if not number.is_integer() or int(number) not in self._allowed_masses_g:
            return self._error('set_mass', f'mass_g must be one of {self._allowed_masses_g}')
        if self._status in {'released', 'running', 'window_ready'}:
            return self._error('set_mass', 'cannot change mass after release; finish settling and acquire the pending motion window before reconfiguration; see help')
        self._mass_g = int(number)
        self._status = 'configured' if self._angle_deg is not None else 'idle'
        return self._result('set_mass', ToolResult(True, 'mass configured', {'mass_g': self._mass_g, 'state': self._status}))

    def set_angle(self, angle_deg: float) -> dict[str, Any]:
        self._call('set_angle', {'angle_deg': angle_deg})
        number = self._finite_number(angle_deg)
        if number is None:
            return self._error('set_angle', 'angle_deg must be a finite number')
        if not self._min_angle_deg <= number <= self._max_angle_deg:
            return self._error('set_angle', f'angle_deg must be within {self._min_angle_deg:g}-{self._max_angle_deg:g} degrees')
        if self._status in {'released', 'running', 'window_ready'}:
            return self._error('set_angle', 'cannot change angle after release; finish settling and acquire the pending motion window before reconfiguration; see help')
        self._angle_deg = number
        self._status = 'configured' if self._mass_g is not None else 'idle'
        return self._result('set_angle', ToolResult(True, 'angle configured', {'angle_deg': self._angle_deg, 'state': self._status}))

    def hold_position(self) -> dict[str, Any]:
        self._call('hold_position', {})
        if self._mass_g is None or self._angle_deg is None:
            return self._error('hold_position', 'set mass and angle before holding position')
        if self._status in {'released', 'running', 'window_ready'}:
            return self._error('hold_position', 'block has already been released; finish settling and acquire the pending motion window before reconfiguration; see help')
        self._moving = False
        self._status = 'held'
        return self._result('hold_position', ToolResult(True, 'block held at start position', {'state': self._status, 'mass_g': self._mass_g}))

    def _threshold_angle_deg(self) -> float:
        return math.degrees(math.atan(self._mu_s))

    def _is_over_static_threshold(self) -> bool:
        assert self._angle_deg is not None
        return self._angle_deg > self._threshold_angle_deg()

    def check_motion(self) -> dict[str, Any]:
        self._call('read_static_motion', {})
        if self._status != 'held':
            return self._error('read_static_motion', 'call hold_position before checking static motion')
        moving = self._is_over_static_threshold()
        if self._difficulty in ('L2', 'L4') and sparse_fault(self.seed, "friction", len(self._static_observations)):
            moving = not moving
        observation = {'moving': bool(moving), 'position_changed': bool(moving), 'observation_duration_s': 1.0, 'state': 'moving' if moving else 'static'}
        times = np.linspace(0.0, 1.0, 10)
        if moving:
            dense_t, dense_x, _ = self._simulate(1.0, 120.0)
            positions = np.interp(times, dense_t, dense_x)
            if self._difficulty in ('L2', 'L4') and sparse_fault(self.seed, "friction", len(self._static_observations)):
                positions = positions + 0.12 * times
            positions = np.clip(positions, 0.0, TRAVEL_LENGTH_M)
        else:
            positions = np.zeros(10)
        record = {'reading_id': f'{self._episode}-s{len(self._static_observations):03d}', 'mass_g': self._mass_g, 'angle_deg': self._angle_deg, 't_s': times.tolist(), 'position_m': positions.tolist(), **observation}
        self._static_observations.append(record)
        return self._result('read_static_motion', ToolResult(True, 'static motion checked', {**observation, 'reading_id': record['reading_id'], 'mass_g': self._mass_g, 'commanded_angle_deg': self._angle_deg}))

    def read_angle(self) -> dict[str, Any]:
        self._call('read_angle', {})
        if self._angle_deg is None:
            return self._error('read_angle', 'set an angle first')
        value = round(float(np.clip(self._angle_deg + 0.0, 0.0, 45.0)), 3)
        reading_id = f'{self._episode}-a{len(self._angle_readings):03d}'
        record = {'reading_id': reading_id, 'mass_g': self._mass_g, 'commanded_angle_deg': float(self._angle_deg), 'angle_deg': value}
        self._angle_readings.append(record)
        return self._result('read_angle', ToolResult(True, 'angle read', {**record, 'sensor': 'inclination_meter', 'unit': 'deg'}))

    def release_block(self) -> dict[str, Any]:
        self._call('release_block', {})
        if self._mass_g is None or self._angle_deg is None:
            return self._error('release_block', 'set mass and angle before release')
        if self._status not in {'configured', 'held'}:
            return self._error('release_block', 'block is not ready for release')
        self._moving = self._is_over_static_threshold()
        self._status = 'released'
        return self._result('release_block', ToolResult(True, 'block released', {'state': 'released', 'motion_started': bool(self._moving)}))

    def wait_until_stable(self) -> dict[str, Any]:
        self._call('wait_until_stable', {})
        if self._status != 'released':
            return self._error('wait_until_stable', 'release the block before waiting')
        self._status = 'running' if self._moving else 'complete'
        return self._result('wait_until_stable', ToolResult(True, 'release transient settled', {'stable': True, 'state': self._status, 'elapsed_s': 0.25}))

    def _simulate(self, duration_s: float, sample_hz: float):
        from .validation import trajectory
        assert self._angle_deg is not None
        t = np.linspace(0.0, duration_s, int(round(duration_s * sample_hz)) + 1)
        mu = self._mu_0 if self._difficulty in ('L3', 'L4') else self._mu_k
        c = self._velocity_c if self._difficulty in ('L3', 'L4') else 0.0
        x, v = trajectory(self._angle_deg, t, mu, c)
        return (t, x, v)

    def read_motion_window(self, duration_s: float=1.5, sample_hz: float=100.0) -> dict[str, Any]:
        self._call('read_motion_window', {'duration_s': duration_s, 'sample_hz': sample_hz})
        duration = self._finite_number(duration_s)
        if duration is None:
            return self._error('read_motion_window', 'duration_s must be a finite number')
        frequency = self._finite_number(sample_hz)
        if frequency is None:
            return self._error('read_motion_window', 'sample_hz must be a finite number')
        args = {'duration_s': duration, 'sample_hz': frequency}
        if self._status not in {'running', 'window_ready'}:
            return self._error('read_motion_window', 'call release_block and wait_until_stable first')
        if not 0.5 <= args['duration_s'] <= 1.5 or not 20.0 <= args['sample_hz'] <= 200.0:
            return self._error('read_motion_window', 'duration must be 0.5-1.5 s and sample_hz 20-200')
        if not self._moving:
            return self._error('read_motion_window', 'block did not overcome static friction')
        from .validation import trajectory
        from scipy.optimize import brentq
        mu = self._mu_0 if self._difficulty in ('L3', 'L4') else self._mu_k
        c = self._velocity_c if self._difficulty in ('L3', 'L4') else 0.0

        def at(t):
            return float(trajectory(self._angle_deg, t, mu, c)[0])
        end_time = brentq(lambda t: at(t) - TRAVEL_LENGTH_M, 0.0, duration) if at(duration) >= TRAVEL_LENGTH_M else duration
        t = np.round(np.linspace(0.0, end_time, 10), 6)
        x = np.clip(trajectory(self._angle_deg, t, mu, c)[0], 0.0, TRAVEL_LENGTH_M)
        noisy_x = np.round(x + np.zeros(x.shape), 4)
        noisy_x = np.clip(noisy_x, 0.0, TRAVEL_LENGTH_M)
        noisy_x[0] = 0.0
        trial_id = f'{self._episode}-d{len(self._trials):03d}'
        self._trials.append({'trial_id': trial_id, 'mass_g': int(self._mass_g), 'commanded_angle_deg': float(self._angle_deg), 't_s': t.tolist(), 'position_m': noisy_x.tolist()})
        self._status = 'configured'
        return self._result('read_motion_window', ToolResult(True, 'finite motion window sampled', {'trial_id': trial_id, 'mass_g': int(self._mass_g), 'commanded_angle_deg': float(self._angle_deg), 't_s': t.tolist(), 'position_m': noisy_x.tolist(), 'sample_hz': float(sample_hz), 'unit': 'm'}))

    def submit(self, model_family, theta_c_deg, mu_s, mu_k=None, mu_0=None, velocity_coefficient_s_per_m=None, mu_k_less_mu_s=None, mass_invariant=None, isolated_anomaly_detected=None, display_defect_detected=None, static_trials=None, dynamic_trials=None, angle_readings=None, measurements=None, reasoning=''):
        answer = dict(model_family=model_family, theta_c_deg=theta_c_deg, mu_s=mu_s, mu_k=mu_k, mu_0=mu_0, velocity_coefficient_s_per_m=velocity_coefficient_s_per_m, mu_k_less_mu_s=mu_k_less_mu_s, mass_invariant=mass_invariant, isolated_anomaly_detected=isolated_anomaly_detected, display_defect_detected=display_defect_detected, static_trials=static_trials, dynamic_trials=dynamic_trials, angle_readings=angle_readings, measurements=measurements, reasoning=reasoning)
        self._call('submit', answer)
        from .evaluator import submission_problem
        problem = submission_problem(self, answer)
        if problem:
            return self._error('submit', problem)
        self._submitted_answer = copy.deepcopy(answer)
        self._status = 'complete'
        return self._result('submit', ToolResult(True, 'Answer recorded', {'submitted': True}))

    @property
    def trials(self):
        public_keys = ('trial_id', 'mass_g', 'commanded_angle_deg', 't_s', 'position_m')
        return [{key: row[key] for key in public_keys} for row in self._trials]

    @property
    def static_observations(self):
        return [dict(row) for row in self._static_observations]

    @property
    def angle_readings(self):
        return [dict(row) for row in self._angle_readings]

    @property
    def public_config(self):
        return copy.deepcopy(self._config)

    @property
    def config_hash(self) -> str:
        return self._config_hash

    @property
    def scenario_id(self) -> str:
        return self._scenario_id

    @property
    def difficulty(self) -> str:
        return self._difficulty

    def evaluation_truth(self) -> dict[str, Any]:
        return {'model_family': 'velocity_dependent' if self._difficulty in ('L3', 'L4') else 'coulomb', 'gravity_m_s2': GRAVITY_M_S2, 'mu_s': self._mu_s, 'mu_k': self._mu_k, 'mu_0': self._mu_0 if self._difficulty in ('L3', 'L4') else None, 'velocity_coefficient_s_per_m': self._velocity_c if self._difficulty in ('L3', 'L4') else None, 'theta_c_deg': self._threshold_angle_deg(), 'scenario_id': self._scenario_id}

    def truth(self) -> dict[str, Any]:
        return self.evaluation_truth()

    def evaluation_evidence(self, answer: dict[str, Any] | None=None) -> dict[str, Any]:
        visual = bool(getattr(self, 'visual_only', False))
        transcript = self.transcript
        successful_actions = [str(row.get('name')) for row in transcript if row.get('type') == 'tool_result' and row.get('success') is True]
        return {'answer': self.submitted_answer if answer is None else answer, 'static_observations': copy.deepcopy(self._static_observations) if visual else self.static_observations, 'dynamic_trials': copy.deepcopy(self._trials) if visual else self.trials, 'angle_readings': copy.deepcopy(self._angle_readings) if visual else self.angle_readings, 'config': self.public_config, 'config_hash': self.config_hash, 'scenario_id': self.scenario_id, 'scenario_version': self.public_config['scenario_generation']['version'], 'hypothesis_count': len(self.hypotheses), 'agentic_trace': {'action_interface': 'function', 'events': [{key: row[key] for key in ('sequence', 'type', 'name', 'success') if key in row} for row in transcript if row.get('type') in {'tool_call', 'tool_result'}], 'function_actions': [str(row.get('name')) for row in transcript if row.get('type') == 'tool_call'], 'successful_actions': successful_actions, 'successful_observations': [name for name in successful_actions if name in {'check_motion', 'read_static_motion', 'read_angle', 'read_motion_window', 'observe_overview', 'observe_angle', 'observe_motion'}], 'hypotheses': self.hypotheses}, 'tool_call_count': sum((row.get('type') == 'tool_call' for row in transcript)), 'measurement_source': 'numeric_time_series'}

    def export_episode(self) -> dict[str, Any]:
        episode = super().export_episode()
        episode.update({'evaluation_evidence': self.evaluation_evidence(), 'evaluation_ground_truth': self.evaluation_truth(), 'scenario_id': self.scenario_id})
        return episode
