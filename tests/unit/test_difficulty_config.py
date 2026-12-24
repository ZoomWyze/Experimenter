"""Configuration is effective, independently bound, private, and fail-fast."""
import copy
import importlib
import json
from pathlib import Path
import tempfile
import unittest
import os
from unittest.mock import patch

from phybench.core.difficulty_config import load_difficulty_config
from phybench.core.evaluator_freeze import evaluator_identity
from phybench.core.sparse_observation import sparse_fault
from phybench.tasks import get_task

def selected(task):
    only=os.environ.get('PHYBENCH_CONFORMANCE_TASKS','').split(',')
    return only==[''] or task in only


TASKS = {
    'gas_seal_diagnosis': 'result_only_v3.json',
    'string_resonance_identification': None,
    'fruit_amino_acid_diagnosis': 'result_only_v3.json',
    'batch_distillation_prep': 'result_only_v4_1.json',
}


class DifficultyConfigTests(unittest.TestCase):
    def test_active_configs_are_bound_without_public_leakage(self):
        for task, shared_file in TASKS.items():
            if not selected(task):continue
            module = importlib.import_module(f'phybench.tasks.{task}.robot_free')
            for level in get_task(task).metadata['difficulties']:
                with self.subTest(task=task, level=level), tempfile.TemporaryDirectory() as directory:
                    lab = module.create_visual_lab(seed=7, difficulty=level, output_dir=directory)
                    cfg = lab._config
                    path = Path(module.__file__).parent / 'configs' / (shared_file or f'{level.lower()}.json')
                    self.assertEqual(cfg, json.loads(path.read_text(encoding='utf-8')))
                    if shared_file:
                        self.assertIn(level, cfg['levels'])
                    else:
                        self.assertEqual((cfg['task'], cfg['difficulty']), (task, level))
                        self.assertEqual(cfg['version'], get_task(task).metadata['version'])
                        self.assertEqual(cfg['anomaly']['enabled'], level in ('L2', 'L4'))
                    self.assertIs(cfg, lab._model.config)
                    public = json.dumps(lab.help())
                    self.assertNotIn('rng_streams', public)
                    self.assertNotIn('anomaly', lab.public_setup())
                    identity = evaluator_identity(task, lab)
                    self.assertNotEqual(identity['bound_config_sha256'], evaluator_identity(task)['bound_config_sha256'])

    def test_changed_sampling_config_changes_models_with_configured_sampling(self):
        cases = (
            ('gas_seal_diagnosis', 'GasModel', 'gas_amount_mol_range', 'n', .009),
            ('string_resonance_identification', 'StringModel', 'linear_density_kg_m_range', 'mu', .0015),
            ('batch_distillation_prep', 'BatchDistillationPrepModel', 'initial_x_range', 'initial_x', .42),
        )
        for task, name, key, attribute, value in cases:
            if not selected(task):continue
            module = importlib.import_module(f'phybench.tasks.{task}.model')
            shared_file = TASKS[task]
            path = Path(module.__file__).parent / 'configs' / (shared_file or 'l1.json')
            cfg = json.loads(path.read_text(encoding='utf-8'))
            cfg['sampling'][key] = [value, value]
            with self.subTest(task=task), patch.object(Path, 'read_text', return_value=json.dumps(cfg)):
                model = getattr(module, name)(seed=7, difficulty='L1')
                self.assertEqual(getattr(model, attribute), value)

    def test_local_anomaly_uses_configured_offset_once(self):
        for task, offset, instrument in (
                ('gas_seal_diagnosis', 'pressure_offset_kpa', 'pressure_kpa'),
                ('string_resonance_identification', 'frequency_offset_hz', 'frequency_hz')):
            if not selected(task):continue
            model = importlib.import_module(f'phybench.tasks.{task}.model')
            api = importlib.import_module(f'phybench.tasks.{task}.robot_free')
            if task=='gas_seal_diagnosis':
                with tempfile.TemporaryDirectory() as root:
                    lab=api.create_lab(seed=7,difficulty='L4',output_dir=root)
                    n=lab._model.n
                    lab._model.config['observation']['pressure_offset_kpa_range'] = [2., 2.]
                    resolution = lab._model.config['noise']['pressure_resolution_kpa']
                    clean = round(lab._model.pressure(lab.volume) / (1000 * resolution)) * resolution
                    offsets = []
                    for _ in range(3):
                        self.assertTrue(lab.wait(0)['success'])
                        offsets.append(abs(lab._latest['pressure_kpa']['value'] - clean))
                    for actual, expected in zip(sorted(offsets), (0., 0., 2.)):
                        self.assertAlmostEqual(actual, expected)
                    self.assertAlmostEqual(lab._model.n,n,places=15)
                    saved=copy.deepcopy(lab._displayed);lab.read_instruments();self.assertEqual(saved,lab._displayed)
                continue
            cfg = load_difficulty_config(Path(model.__file__).parent, 'L2', version=model.TASK.metadata['version'])
            custom = copy.deepcopy(cfg)
            custom['anomaly'][offset] += 2.
            with tempfile.TemporaryDirectory() as root:
                with patch.object(model, 'load_difficulty_config', return_value=cfg):
                    normal = api.create_lab(seed=7, difficulty='L2', output_dir=Path(root)/'normal')
                with patch.object(model, 'load_difficulty_config', return_value=custom):
                    changed = api.create_lab(seed=7, difficulty='L2', output_dir=Path(root)/'changed')
                for lab in (normal, changed):
                    for _ in range(3):
                        self.assertTrue(lab.wait(seconds=3)['success'])
                left = [r['value'] for r in normal._displayed if r['instrument'] == instrument]
                right = [r['value'] for r in changed._displayed if r['instrument'] == instrument]
                for index, (baseline, adjusted) in enumerate(zip(left, right)):
                    expected = 2. if sparse_fault(normal.seed, task, index) else 0.
                    self.assertAlmostEqual(adjusted - baseline, expected)

    def test_loader_rejects_invalid_parameters_and_never_reuses_mutated_config(self):
        module = importlib.import_module('phybench.tasks.gas_seal_diagnosis.model')
        # This loader test explicitly targets the preserved historical schema.
        historical=json.loads((Path(module.__file__).parent/'configs/l1.json').read_text())
        original = load_difficulty_config(Path(module.__file__).parent, 'L1', version=historical['version'])
        with tempfile.TemporaryDirectory() as root:
            directory = Path(root)/original['task']
            (directory/'configs').mkdir(parents=True)
            path = directory/'configs/l1.json'
            def write(config):
                path.write_text(json.dumps(config), encoding='utf-8')
            write(original)
            first = load_difficulty_config(directory, 'L1', version=original['version'])
            first['sampling'].clear()
            self.assertTrue(load_difficulty_config(directory, 'L1', version=original['version'])['sampling'])
            for section, key, value in (
                    ('sampling', 'gas_amount_mol_range', [.02, .01]),
                    ('noise', 'pressure_resolution_kpa', 0),
                    ('noise', 'pressure_kpa_range', [0, float('nan')]),
                    ('rng_streams', 'normal', True),
                    ('anomaly', 'enabled', 'true')):
                broken = copy.deepcopy(original)
                broken[section][key] = value
                write(broken)
                with self.subTest(key=key), self.assertRaises(ValueError):
                    load_difficulty_config(directory, 'L1', version=original['version'])
            write(original)
            with self.assertRaises(ValueError):
                load_difficulty_config(directory, 'L1', version='wrong')
            with self.assertRaises((ValueError,FileNotFoundError)):
                load_difficulty_config(directory, 'L4', version=original['version'])

    def test_fruit_peak_offset_uses_active_config(self):
        if not selected('fruit_amino_acid_diagnosis'):
            self.skipTest('outside the requested task scope')
        from phybench.tasks.fruit_amino_acid_diagnosis.model import FruitPrepModel

        clean = FruitPrepModel(7, 'L1')
        disturbed = FruitPrepModel(7, 'L2')
        disturbed.config['observation']['offset_area'] = [20., 20.]
        deltas = [abs(disturbed.peak(1., 1.) - clean.peak(1., 1.)) for _ in range(3)]
        self.assertEqual(sorted(deltas), [0., 0., 20.])

    def test_distillation_fault_uses_configured_fraction_and_fresh_sample_position(self):
        if not selected('batch_distillation_prep'):
            self.skipTest('outside the requested task scope')
        from phybench.tasks.batch_distillation_prep import model

        path = Path(model.__file__).parent / 'configs' / TASKS['batch_distillation_prep']
        config = json.loads(path.read_text(encoding='utf-8'))
        config['anomaly']['eligible_fraction_ids'] = [1]
        config['anomaly']['eligible_fresh_sample_positions'] = [2]
        with patch.object(Path, 'read_text', return_value=json.dumps(config)):
            lab_model = model.BatchDistillationPrepModel(seed=7, difficulty='L2')
        samples = [
            dict(id=0, source='standard', parent=None, x=.5),
            dict(id=1, source='fraction', parent=0, x=.5),
            dict(id=2, source='fraction', parent=1, x=.5),
            dict(id=3, source='fraction', parent=1, x=.5),
        ]
        for sample in samples[:-1]:
            self.assertFalse(lab_model.refractive_display(sample)[1])
        self.assertFalse(lab_model.refractive_display(samples[2])[1])
        self.assertTrue(lab_model.refractive_display(samples[3])[1])
