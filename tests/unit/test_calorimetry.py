"""Thermal model, display, and final scientific-result regressions."""
import copy
import math
import tempfile
import unittest

from phybench.core.execution import MAX_TOOL_REQUESTS, request_count
from phybench.robot_free.isolation import dispatch, public_tools
from phybench.tasks.calorimetry.evaluator import evaluate_episode
from phybench.tasks.calorimetry.model import CALORIMETRY_DIFFICULTIES, CalorimetryModel
from phybench.tasks.calorimetry.robot_free import create_lab, create_visual_lab, reference_solve
from phybench.tasks.calorimetry.textures import SCALE_LENGTH_M, SCALE_MARGIN_M, scale_position_m
from tools.evaluation.audit_identification_result_only import public_truth_answer


class CalorimetryModelTests(unittest.TestCase):
    def test_matching_levels_have_same_physics_and_sparse_display_changes(self):
        for seed in range(20):
            for clean_level, disturbed_level in (('L1', 'L2'), ('L3', 'L4')):
                with self.subTest(seed=seed, level=disturbed_level):
                    clean = CalorimetryModel(seed=seed, difficulty=clean_level)
                    disturbed = CalorimetryModel(seed=seed, difficulty=disturbed_level)
                    self.assertEqual(clean.truth(), disturbed.truth())
                    temperature = clean.mixture_temperature(60)
                    normal = [clean.displayed(temperature, index=i, time_s=60) for i in range(16)]
                    displayed = [disturbed.displayed(temperature, index=i, time_s=60) for i in range(16)]
                    affected = [i for i, (a, b) in enumerate(zip(normal, displayed)) if a != b]
                    self.assertEqual(len(affected), 2)
                    self.assertLess(affected[0], 3)
                    self.assertIn(affected[1], range(8, 16))
                    self.assertEqual(displayed, [disturbed.displayed(temperature, index=i, time_s=60)
                                                 for i in range(16)])

    def test_temperature_obeys_heat_equation_and_cools_to_room(self):
        for seed in range(20):
            for level in ('L1', 'L3'):
                model = CalorimetryModel(seed=seed, difficulty=level)
                self.assertEqual(model.calorimeter_heat_capacity_j_per_k, 0)
                self.assertEqual(model.slow_fraction == 0, level == 'L1')
                self.assertAlmostEqual(model.mixture_temperature(0), model.mixed_initial_c)
                for time in (1, 10, 30, 60, 150):
                    h = .001
                    derivative = (model.mixture_temperature(time+h) - model.mixture_temperature(time-h)) / (2*h)
                    slow = model.slow_fraction
                    power = model.delta_t_k * ((1-slow)*math.exp(-time/8)/8 + slow*math.exp(-time/45)/45)
                    expected = power - model.heat_loss_per_s * (model.mixture_temperature(time)-model.room_c)
                    self.assertAlmostEqual(derivative, expected, places=7)
                self.assertAlmostEqual(model.mixture_temperature(20000), model.room_c, places=6)

    def test_temperature_rise_matches_the_heat_balance(self):
        model = CalorimetryModel(seed=5)
        heat = -model.delta_h_kj_per_mol * 1000 * model.moles
        self.assertAlmostEqual(model.delta_t_k, heat / (model.solution_mass_g * 4.18), places=9)
        self.assertLess(model.mixture_temperature(600), model.mixed_initial_c + model.delta_t_k)

    def test_scale_maps_the_range_onto_the_plate(self):
        self.assertAlmostEqual(scale_position_m(10), SCALE_MARGIN_M)
        self.assertAlmostEqual(scale_position_m(50), SCALE_LENGTH_M - SCALE_MARGIN_M)


class CalorimetryOutcomeTests(unittest.TestCase):
    def test_reference_all_levels_tracks(self):
        for factory in (create_lab, create_visual_lab):
            for level in CALORIMETRY_DIFFICULTIES:
                for seed in range(20):
                    with self.subTest(track=factory.__name__, level=level, seed=seed), tempfile.TemporaryDirectory() as directory:
                        lab = factory(seed=seed, difficulty=level, output_dir=directory)
                        reference_solve(lab)
                        result = evaluate_episode(lab, lab.submitted_answer)
                        self.assertTrue(result['passed'], result['failed_gates'])
                        self.assertEqual(result['score_weights'], {})
                        self.assertLessEqual(request_count(lab), MAX_TOOL_REQUESTS)

    def test_wrong_scientific_output_and_optional_measurements(self):
        with tempfile.TemporaryDirectory() as directory:
            lab = create_lab(seed=0, output_dir=directory)
            answer = public_truth_answer(lab)
            invalid = copy.deepcopy(answer)
            invalid['response_model']['constants']['rise'] = float('nan')
            invalid_reply = dispatch(public_tools(lab), dict(name='submit', args=[], kwargs=invalid))
            self.assertFalse(invalid_reply['success'])
            self.assertIsNone(lab.submitted_answer)
            reference_solve(lab)
            optional = dict(lab.submitted_answer, measurements=[{'reading_id': 'other'}])
            self.assertTrue(evaluate_episode(lab, optional)['passed'])
            wrong = copy.deepcopy(lab.submitted_answer)
            wrong['response_model']['outputs']['enthalpy_kj_mol'] = '0'
            result = evaluate_episode(lab, wrong)
            self.assertFalse(result['outcome']['scientific_result_correct'])
            self.assertIsNone(result['outcome']['evidence_sufficient'])
            with self.assertRaises(ValueError):
                lab.wait(30)

    def test_wrong_localization_fails_independently_of_science(self):
        with tempfile.TemporaryDirectory() as directory:
            lab = create_visual_lab(seed=19, difficulty='L4', output_dir=directory)
            reference_solve(lab)
            self.assertTrue(evaluate_episode(lab, lab.submitted_answer)['passed'])
            wrong = dict(lab.submitted_answer, measurement_assessment=dict(anomaly_detected=False, affected_readings=[]))
            result = evaluate_episode(lab, wrong)
            self.assertTrue(result['valid'])
            self.assertEqual(result['failed_gates'], ['measurement_diagnosis'])

    def test_budget_does_not_erase_correct_science(self):
        with tempfile.TemporaryDirectory() as directory:
            lab = create_lab(seed=43, difficulty='L3', output_dir=directory)
            reference_solve(lab)
            lab._execution_tool_requests = MAX_TOOL_REQUESTS + 1
            result = evaluate_episode(lab, lab.submitted_answer)
            self.assertTrue(result['outcome']['scientific_result_correct'])
            self.assertFalse(result['outcome']['budget_compliant'])
            self.assertFalse(result['passed'])

    def test_visual_receipt_defers_until_selected_images_consumed(self):
        with tempfile.TemporaryDirectory() as directory:
            lab=create_visual_lab(seed=0,output_dir=directory);reply=lab.place_thermometer('acid')
            self.assertNotIn('temperature_c',reply['observation']);rid=reply['observation']['reading_id']
            capture=dict(view='thermometer',image_path=str(lab.frame_dir/'thermometer.png'))
            lab.on_capture_prepared('place_thermometer',{'place':'acid'},capture)
            self.assertNotIn(rid,getattr(lab,'_evidence_receipts',set()))
            lab.on_model_images_selected('place_thermometer',{'place':'acid'},[capture])
            self.assertNotIn(rid,lab._evidence_receipts)
            lab.on_model_inputs_delivered();self.assertIn(rid,lab._evidence_receipts)
