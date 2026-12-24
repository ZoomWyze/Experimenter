"""Difficulty describes the evidence obstacle, independently of the subject."""

import copy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock

import numpy as np

from phybench.tasks.gravity import robot_free as gravity
from phybench.tasks.gravity.isaac_scene import GravityIsaacScene
from phybench.tasks.gravity.model import GravityModel
from phybench.tasks.titration import robot_free as titration
from phybench.tasks.titration.model import TitrationModel


class DifficultyUnificationTests(unittest.TestCase):
    def test_l2_preserves_baseline_science_and_l3_covers_all_variants(self):
        for seed in range(100):
            for level in ('L1', 'L2'):
                g = GravityModel(seed=seed, difficulty=level).parameters
                self.assertEqual(g.model_family, 'constant_normal')
                self.assertTrue(4.0 <= g.base_g_m_s2 <= 13.5)
                self.assertEqual(g.base_g_m_s2,
                                 GravityModel(seed=seed, difficulty='L1').parameters.base_g_m_s2)
                t = TitrationModel(seed=seed, difficulty=level).truth()
                self.assertEqual(t['model_family'], 'strong_monoprotic')
                self.assertTrue(0.07 <= t['acid_concentration_M'] <= 0.15)
        self.assertEqual({GravityModel(seed=s, difficulty='L3').parameters.model_family for s in range(20)},
                         {'time_varying'})
        self.assertEqual({TitrationModel(seed=s, difficulty='L3').truth()['model_family'] for s in range(20)},
                         {'weak_monoprotic', 'diprotic', 'strong_weak_mixture'})

    def test_gravity_sparse_clock_errors_preserve_physics_and_replay(self):
        from phybench.tasks.gravity.display import clock_reading_s
        for seed in range(6):
            with tempfile.TemporaryDirectory() as directory:
                lab=gravity.create_visual_lab(seed=seed,difficulty='L2',output_dir=directory)
                offsets=[]
                for _ in range(4):
                    lab.set_drop_height(1.25);lab.release_apple();state=lab.scene_state()
                    offsets.append(state['timer_error_offsets_s'])
                    expected=lab._model.simulate_drop(1.25)
                    np.testing.assert_equal(state['trajectory_t_s'],expected['t_s'])
                    np.testing.assert_equal(state['trajectory_height_m'],expected['height_m'])
                    self.assertIn(sum(v!=0 for v in offsets[-1]),(0,3,4))
                    scene=GravityIsaacScene(MagicMock());scene.sync(state)
                    scene._set_timer_display=MagicMock();scene.capture_at(.2)
                    scene._set_timer_display.assert_called_with(clock_reading_s(.2,offsets[-1]))
                self.assertNotEqual(offsets[0],offsets[-1])

    def test_titration_rereading_and_renderer_input_preserve_faulty_display(self):
        for factory in (titration.create_lab, titration.create_visual_lab):
            with tempfile.TemporaryDirectory() as directory:
                lab = factory(seed=0, difficulty='L2', output_dir=Path(directory))
                lab.prepare_sample()
                while lab.truth()['anomaly'] is None:
                    self.assertTrue(lab.add_titrant(1.0)['success'])
                state = lab.scene_state()
                faulty = state['ph_display']
                if lab.visual_only:
                    lab.observe(view='ph_meter')
                    lab.observe(view='ph_meter')
                else:
                    self.assertEqual(lab.read_instruments()['observation']['ph'], faulty)
                    self.assertEqual(lab.read_instruments()['observation']['ph'], faulty)
                self.assertEqual(lab.scene_state()['ph_display'], faulty)

    def test_l2_review_required_without_measurement_report_on_either_track(self):
        for task in (gravity, titration):
            for factory in (task.create_lab, task.create_visual_lab):
                with self.subTest(task=task.__name__, track=factory.__name__), tempfile.TemporaryDirectory() as directory:
                    lab = factory(seed=2, difficulty='L2', output_dir=Path(directory))
                    task.reference_solve(lab)
                    answer = copy.deepcopy(lab.submitted_answer)
                    self.assertTrue(task.evaluate_episode(lab, answer)['passed'])
                    answer.pop('measurements', None)
                    self.assertTrue(task.evaluate_episode(lab, answer)['passed'])
                    # The public broker converts observation_review to this
                    # private evaluator representation before storing it.
                    answer.pop('measurement_assessment')
                    self.assertFalse(task.evaluate_episode(lab, answer)['passed'])


if __name__ == '__main__':
    unittest.main()
