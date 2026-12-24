"""Tests required by docs/experiment-spec.md, section 9."""

import copy
import tempfile
import unittest
from pathlib import Path
import numpy as np

from PIL import Image
from pxr import Usd
from phybench.core.sparse_observation import sparse_fault
from phybench.tasks.damped_oscillator_identification.assets import DampedOscillatorIdentificationBench
from phybench.tasks.damped_oscillator_identification import robot_free as task
from tests.unit.identification_contract_cases import contract_case


class DampedOscillatorIdentificationRenderingTests(unittest.TestCase):
    def test_decay_readout_and_plot_share_public_samples(self):
        with tempfile.TemporaryDirectory() as directory:
            stage = Usd.Stage.CreateInMemory()
            bench = DampedOscillatorIdentificationBench(stage, "/World/Oscillator", texture_dir=directory).build()
            bench.set_state({"displayed": [{"instrument": "decay_time_s", "value": 0.2}, {"instrument": "decay_amplitude_mm", "value": 0.643}]})
            bench.camera_view("decay_values")
            self.assertEqual([r['value'] for r in bench._decay_records], [.2, .643])
            with Image.open(Path(bench.faces['decay_plot'].file_input.Get().path)) as image:
                self.assertEqual(image.size, (1024, 512))
            self.assertAlmostEqual(bench.mass_body_op.Get()[2], -.000643)
            bench.camera_view("decay_plot")
            self.assertEqual(bench.faces["decay_plot"].signature[2:4], ((0.2,), (0.643,)))

    def test_displayed_readings_map_to_texture_positions(self):
        with tempfile.TemporaryDirectory() as directory:
            bench = DampedOscillatorIdentificationBench(Usd.Stage.CreateInMemory(), "/World/Oscillator", texture_dir=directory).build()
            face = bench.faces["decay_plot"]
            face.set_plot([4.0], [0.5], x_label="time (s)", y_label="envelope (mm)", x_range=(0, 8), y_range=(0, 1))
            texture = Path(face.file_input.Get().path)
            self.assertEqual(texture.parent, Path(directory))
            self.assertEqual(face.emission_file_input.Get().path, str(texture))
            with Image.open(texture) as image:
                self.assertEqual(image.getpixel((546, 267)), (176, 35, 24))
                self.assertLess(sum(image.getpixel((546, 267))), sum(image.getpixel((550, 200))))
            self.assertEqual(face.signature[2:4], ((4.0,), (0.5,)))

    def test_current_readbacks_latest_decay_and_separate_drive_amplitudes(self):
        with tempfile.TemporaryDirectory() as directory:
            lab = task.create_lab(seed=7, difficulty='L2', output_dir=Path(directory))
            bench = DampedOscillatorIdentificationBench(Usd.Stage.CreateInMemory(), '/World/Oscillator', texture_dir=directory).build()
            lab.free_decay(); lab.free_decay(); lab.drive_sample(); lab.set_drive_amplitude(.1); lab.set_drive_frequency(3.); lab.drive_sample()
            bench.set_state(lab.scene_state())
            self.assertEqual({r['reading_id'] for r in bench._decay_records}, set(lab.events[1]['reading_ids']))
            self.assertEqual(bench.faces['response_plot'].signature[2:4], ((3.,), (next(r['value'] for r in reversed(lab._displayed) if r['instrument'] == 'response_amplitude_mm'),)))
            old = bench.faces['motion_sensor'].file_input.Get().path
            lab.set_drive_frequency(4.); bench.set_state(lab.scene_state()); self.assertEqual(old, bench.faces['motion_sensor'].file_input.Get().path)
            for view in lab.views:
                self.assertEqual(len(bench.camera_view(view)), 2)


class DampedOscillatorIdentificationScientificTests(unittest.TestCase):
    task_id = "damped_oscillator_identification"

    def test_result_only_contract_scenarios(self):
        for scenario in ('report', 'prediction', 'receipt', 'review', 'science', 'validity'):
            contract_case(self, self.task_id, scenario)

    def test_public_setup_and_l1_l2_sparse_pairing(self):
        with tempfile.TemporaryDirectory() as directory:
            labs = [task.create_lab(seed=7, difficulty=level, output_dir=Path(directory) / level) for level in ('L1', 'L2', 'L3')]
            self.assertTrue(all(l.public_setup() == labs[0].public_setup() for l in labs))
            for lab in labs[:2]:
                lab.free_decay(); lab.drive_sample(); lab.drive_sample()
                before = copy.deepcopy(lab._displayed); lab.read_instruments(); self.assertEqual(before, lab._displayed)
                lab.drive_sample(); lab.drive_sample()
            a, b = labs[:2]; va = np.array([r['value'] for r in a._displayed]); vb = np.array([r['value'] for r in b._displayed])
            fault_idx = next(i for i in range(3) if sparse_fault(7, self.task_id, i))
            anomaly = a.events[1 + fault_idx]['reading_ids'][2]
            index = next(i for i, r in enumerate(a._displayed) if r['reading_id'] == anomaly)
            self.assertAlmostEqual(vb[index] - va[index], .160)
            np.testing.assert_allclose(np.delete(va, index), np.delete(vb, index))
            self.assertEqual(a._model.truth()['natural_frequency_hz'], b._model.truth()['natural_frequency_hz'])
            self.assertEqual(a._model.truth()['damping_ratio'], b._model.truth()['damping_ratio'])


if __name__ == "__main__":
    unittest.main()
