"""Tests required by docs/experiment-spec.md, section 9."""

import copy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image
from pxr import Usd
from phybench.core.sparse_observation import sparse_fault
from phybench.tasks.double_slit_geometry_identification.assets import DoubleSlitGeometryIdentificationBench
from phybench.tasks.double_slit_geometry_identification import robot_free as task
from phybench.tasks.double_slit_geometry_identification.instrument_panel import sample_panel
from tests.unit.identification_contract_cases import contract_case


class DoubleSlitGeometryIdentificationRenderingTests(unittest.TestCase):
    def test_readout_pages_cover_every_sample_without_overlap(self):
        with tempfile.TemporaryDirectory() as directory:
            stage = Usd.Stage.CreateInMemory()
            bench = DoubleSlitGeometryIdentificationBench(stage, "/World/Slit", texture_dir=directory).build()
            lab = task.create_lab(seed=0, output_dir=directory); lab.capture_pattern()
            bench.set_state(lab.scene_state())
            shown = set()
            for page in range(1, 4):
                with patch('phybench.tasks.double_slit_geometry_identification.assets.sample_panel', wraps=sample_panel) as panel:
                    bench.camera_view(f"pattern_values_{page}")
                rows, event_id, index = panel.call_args.args
                self.assertEqual(event_id, lab.events[0]['event_id']); self.assertEqual(index, page - 1)
                ids = lab._visible_ids({f'pattern_values_{page}'})
                self.assertEqual(len(ids), 54); self.assertFalse(shown & set(ids)); shown.update(ids)
                with Image.open(Path(bench.faces['pattern'].file_input.Get().path)) as image:
                    self.assertEqual(image.size, (1024, 512))
            self.assertEqual(shown, {r['reading_id'] for r in lab.displayed if r['instrument'] in ('intensity', 'screen_position_mm')})
            bench.camera_view("pattern")
            self.assertEqual(bench.faces["pattern"].signature[0], "plot")

    def test_displayed_readings_map_to_texture_positions(self):
        with tempfile.TemporaryDirectory() as directory:
            bench = DoubleSlitGeometryIdentificationBench(Usd.Stage.CreateInMemory(), "/World/DoubleSlit", texture_dir=directory).build()
            face = bench.faces["pattern"]
            face.set_plot([4.0], [0.5], x_label="position (mm)", y_label="intensity", x_range=(0, 8), y_range=(0, 1))
            texture = Path(face.file_input.Get().path)
            self.assertEqual(texture.parent, Path(directory))
            self.assertEqual(face.emission_file_input.Get().path, str(texture))
            with Image.open(texture) as image:
                self.assertEqual(image.getpixel((546, 267)), (176, 35, 24))
                self.assertLess(sum(image.getpixel((546, 267))), sum(image.getpixel((550, 200))))
            self.assertEqual(face.signature[2:4], ((4.0,), (0.5,)))

    def test_old_readback_controls_and_incomplete_latest_pattern_do_not_mix(self):
        with tempfile.TemporaryDirectory() as directory:
            lab = task.create_lab(seed=20, difficulty='L1', output_dir=directory); lab.capture_pattern()
            lab.set_wavelength(600); lab.set_screen_distance(1.2)
            bench = DoubleSlitGeometryIdentificationBench(Usd.Stage.CreateInMemory(), '/World/DoubleSlit', texture_dir=directory).build()
            with patch('phybench.tasks.double_slit_geometry_identification.assets.control_panel') as panel:
                from phybench.tasks.double_slit_geometry_identification.instrument_panel import control_panel
                panel.side_effect = control_panel; bench.set_state(lab.scene_state())
            self.assertEqual(panel.call_args_list[0].args[1]['value'], 500.)
            self.assertEqual(panel.call_args_list[0].args[4], 600)
            lab.capture_pattern(); state = lab.scene_state(); state['displayed'] = state['displayed'][:-1]
            bench.set_state(state); self.assertFalse(bench._raw_records)
            self.assertEqual(bench.faces['pattern'].signature[2], ())


class DoubleSlitGeometryIdentificationScientificTests(unittest.TestCase):
    task_id = "double_slit_geometry_identification"

    def test_result_only_contract_scenarios(self):
        for scenario in ('report', 'prediction', 'receipt', 'review', 'science', 'validity'):
            contract_case(self, self.task_id, scenario)

    def test_public_physics_and_sparse_noise_pairing(self):
        with tempfile.TemporaryDirectory() as directory:
            for seed in range(6):
                labs = [task.create_lab(seed=seed, difficulty=level, output_dir=Path(directory) / f'{seed}-{level}') for level in ('L1', 'L2', 'L3')]
                self.assertEqual(labs[0].public_setup(), labs[1].public_setup()); self.assertEqual(labs[0].public_setup(), labs[2].public_setup())
                for event in range(3):
                    for lab in labs:
                        lab.capture_pattern()
                    a, b = [[r['value'] for r in lab.displayed[-164:] if r['instrument'] == 'intensity'] for lab in labs[:2]]
                    faulty = sparse_fault(seed, self.task_id, event)
                    for index, (x, y) in enumerate(zip(a, b)):
                        self.assertEqual(y, min(1., round(x + .18, 3)) if faulty and 38 <= index < 43 else x)
                state = copy.deepcopy(labs[1].scene_state()); labs[1].observe('pattern_values_2'); self.assertEqual(state, labs[1].scene_state())


if __name__ == "__main__":
    unittest.main()
