import tempfile
import unittest

import numpy as np

from phybench.tasks.circuit.evaluator import evaluate_episode
from phybench.tasks.circuit.model import AMMETER_FULL_SCALE_A, RHEOSTAT_RANGE_OHM, CircuitModel
from phybench.tasks.circuit.robot_free import create_lab, create_visual_lab, reference_solve
from phybench.tasks.circuit.textures import SWEEP_DEG, needle_angle_deg

LEVELS = ("L1", "L2", "L3", "L4")


class CircuitModelTests(unittest.TestCase):
    def test_terminal_voltage_follows_the_cell_law(self):
        model = CircuitModel(seed=4)
        voltage, current = model.true_readings(6.0)
        self.assertAlmostEqual(voltage, model.emf_v - current * model.internal_resistance_ohm, places=12)
        self.assertEqual(model.true_readings(None), (model.emf_v, 0.0))

    def test_current_never_exceeds_the_ammeter_range(self):
        for level in LEVELS:
            for seed in range(40):
                model = CircuitModel(seed=seed, difficulty=level)
                voltage, current = model.true_readings(RHEOSTAT_RANGE_OHM[0])
                self.assertLess(current, AMMETER_FULL_SCALE_A)
                self.assertAlmostEqual(voltage, model.emf_v - model.internal_resistance_ohm * current - model.polarization_ohm_per_a * current**2)

    def test_isolated_loaded_anomaly_is_repeatable_and_not_consumed_by_open_readings(self):
        for seed in range(20):
            model = CircuitModel(seed=seed, difficulty="L2")
            for index in range(10):
                voltage, _ = model.displayed(None, index=index)
                self.assertAlmostEqual(voltage, model.emf_v, delta=0.02)
            errors = []
            for index in range(10, 16):
                pair = model.displayed(5.0, index=index)
                self.assertEqual(pair, model.displayed(5.0, index=index))
                errors.append(abs(pair[0] - model.true_readings(5.0)[0]) > 0.10)
            self.assertEqual(sum(errors), 1)

    def test_needle_angles_span_the_sweep(self):
        self.assertAlmostEqual(needle_angle_deg(0.0, 3.0), -SWEEP_DEG / 2)
        self.assertAlmostEqual(needle_angle_deg(3.0, 3.0), SWEEP_DEG / 2)
        self.assertAlmostEqual(needle_angle_deg(1.5, 3.0), 0.0)


class CircuitOutcomeTests(unittest.TestCase):
    def test_review_accepts_matching_reading_context(self):
        from phybench.core.measurement_diagnosis import correct, targets
        with tempfile.TemporaryDirectory() as directory:
            lab=create_lab(seed=7,difficulty='L2',output_dir=directory)
            for resistance in (5.,10.,20.,2.):
                lab.open_switch();lab.set_rheostat(resistance);lab.close_switch()
            target=targets(lab)[0]
            row=next(r for r in lab.readings if r['reading_id']==target['observation']['reading_id'])
            report={'anomaly_detected':True,'affected_readings':[{
                **target,'observation':{'reading_id':row['reading_id'],'reading':row['index'],
                    'switch_closed':row['closed'],'rheostat_ohm':row['rheostat_ohm']}}]}
            self.assertTrue(correct(lab,{'measurement_assessment':report}))
            report['affected_readings'][0]['observation']['rheostat_ohm']=99.
            self.assertFalse(correct(lab,{'measurement_assessment':report}))

    def test_reference_all_levels_and_tracks(self):
        for factory in (create_lab,create_visual_lab):
            for level in LEVELS:
                for seed in range(20):
                    with self.subTest(track=factory.__name__,level=level,seed=seed), tempfile.TemporaryDirectory() as directory:
                        lab=factory(seed=seed,difficulty=level,output_dir=directory)
                        reference_solve(lab)
                        result=evaluate_episode(lab,lab.submitted_answer)
                        self.assertTrue(result['passed'],result['failed_gates'])
                        self.assertTrue(result['outcome']['scientific_result_correct'])
                        self.assertIsNone(result['outcome']['evidence_sufficient'])
                        self.assertEqual(result['outcome']['evidence_status'], 'not_assessed')
                        self.assertEqual(result['score_components'],{})
                        self.assertLessEqual(sum(r['type']=='tool_call' for r in lab.transcript),200)

    def test_science_pairing_and_fixed_anomaly(self):
        for seed in range(20):
            a=CircuitModel(seed=seed,difficulty='L1');b=CircuitModel(seed=seed,difficulty='L2')
            self.assertEqual(a.emf_v,b.emf_v);self.assertEqual(a.internal_resistance_ohm,b.internal_resistance_ohm)
            faults=[]
            for i in range(1,7):
                self.assertEqual(a.true_readings(5.),b.true_readings(5.))
                left=a.displayed(5.,index=i);right=b.displayed(5.,index=i)
                self.assertEqual(right,b.displayed(5.,index=i))
                if left!=right:faults.append(i)
            self.assertEqual(len(faults),1)
        model=CircuitModel(seed=0,difficulty='L2')
        for i in range(10):model.displayed(5.,index=i,independent=False)
        self.assertEqual(model._anomaly_index,-1)
        for i in range(10,13):model.displayed(5.,index=i,independent=True)
        self.assertGreaterEqual(model._anomaly_index,10)

    def test_no_evidence_and_wrong_science_are_independent(self):
        import copy
        from tools.evaluation.audit_identification_result_only import truth_answer
        with tempfile.TemporaryDirectory() as directory:
            lab=create_lab(seed=7,difficulty='L3',output_dir=directory)
            answer=truth_answer(lab)
            answer.update(measurements=[],reasoning='Correct result with no observations')
            result=evaluate_episode(lab,answer)
            self.assertTrue(result['outcome']['scientific_result_correct'])
            self.assertIsNone(result['outcome']['evidence_sufficient']);self.assertTrue(result['passed'])
            wrong=copy.deepcopy(answer);wrong['internal_resistance_ohm']*=2
            result=evaluate_episode(lab,wrong)
            self.assertFalse(result['outcome']['scientific_result_correct'])
            self.assertFalse(result['passed'])

    def test_optional_reports_and_receipts_do_not_replace_review(self):
        import copy
        with tempfile.TemporaryDirectory() as directory:
            lab=create_visual_lab(seed=0,difficulty='L2',output_dir=directory)
            reference_solve(lab)
            for kind in ('forged','duplicate','cross_episode','missing_anomaly','undelivered'):
                clone=copy.deepcopy(lab);answer=copy.deepcopy(clone.submitted_answer)
                if kind=='forged':answer['measurements']=[{'value': 'incorrect'}]
                if kind=='duplicate':answer['measurements']=[{'reading_id':'x'}]*2
                if kind=='cross_episode':answer['measurements']=[{'reading_id':'other-episode:1'}]
                if kind=='missing_anomaly':answer['measurements']=[]
                if kind=='undelivered':clone._received_meters={}
                result=evaluate_episode(clone,answer)
                self.assertTrue(result['passed'],(kind,result['reason']))
                self.assertIsNone(result['outcome']['evidence_sufficient'])
            wrong=copy.deepcopy(lab.submitted_answer)
            wrong['measurement_assessment']={'anomaly_detected':False,'affected_readings':[]}
            self.assertFalse(evaluate_episode(lab,wrong)['outcome']['scientific_result_correct'])

    def test_input_validity_freeze_and_budget(self):
        from phybench.robot_free.isolation import dispatch, public_tools
        from phybench.core.execution import MAX_TOOL_REQUESTS
        from tools.evaluation.audit_identification_result_only import public_truth_answer
        import copy
        with tempfile.TemporaryDirectory() as directory:
            lab=create_lab(seed=0,difficulty='L1',output_dir=directory)
            tools=public_tools(lab)
            answer=public_truth_answer(lab)
            # Response-program constants can be booleans for logical
            # expressions; malformed numeric strings and nonfinite values
            # must still be rejected before submission freezes.
            for value in ('1.5',float('nan'),float('inf'),10**400):
                bad=copy.deepcopy(answer);bad['response_model']['constants']['E']=value
                reply=dispatch(tools,{'name':'submit','args':[],'kwargs':bad})
                self.assertFalse(reply['success']);self.assertIsNone(lab.submitted_answer)
            self.assertTrue(dispatch(tools,{'name':'submit','args':[],'kwargs':answer})['success'])
            with self.assertRaises(ValueError):lab.open_switch()
            over=copy.deepcopy(lab)
            over._execution_tool_requests=MAX_TOOL_REQUESTS+1
            result=evaluate_episode(over,over.submitted_answer)
            self.assertTrue(result['outcome']['scientific_result_correct'])
            self.assertIsNone(result['outcome']['evidence_sufficient']);self.assertFalse(result['passed'])

    def test_optional_hypothesis_and_alternative_loads(self):
        import phybench.tasks.circuit.robot_free as api
        old=api.REFERENCE_LOADS_OHM
        try:
            api.REFERENCE_LOADS_OHM=(2.,4.,6.,9.,13.,18.,20.)
            for level in LEVELS:
                with tempfile.TemporaryDirectory() as directory:
                    lab=create_lab(seed=37,difficulty=level,output_dir=directory)
                    # No hypothesis is recorded at all; acquiring first is allowed.
                    lab.state_hypothesis=lambda *args,**kwargs:None
                    reference_solve(lab)
                    self.assertTrue(evaluate_episode(lab,lab.submitted_answer)['passed'])
        finally:api.REFERENCE_LOADS_OHM=old

    def test_visual_receipts_need_selected_delivered_dials(self):
        with tempfile.TemporaryDirectory() as directory:
            lab=create_visual_lab(seed=0,output_dir=directory)
            reply=lab.close_switch();rid=reply['observation']['reading_id']
            self.assertNotIn('voltage_v',reply['observation']);self.assertNotIn('current_a',reply['observation'])
            capture={'frames':[{'view':'voltmeter','image_path':str(lab.frame_dir/'v.png')},
                               {'view':'ammeter','image_path':str(lab.frame_dir/'i.png')}]}
            lab.on_capture_prepared('close_switch',{},capture)
            self.assertNotIn(rid,lab._received_meters)
            lab.on_model_images_selected('close_switch',{},capture['frames'][:1])
            self.assertNotIn(rid,lab._received_meters)
            lab.on_model_inputs_delivered()
            self.assertEqual(lab._received_meters[rid],{'voltmeter'})
            lab.on_capture_prepared('observe',{},capture)
            lab.on_model_images_selected('observe',{},capture['frames'][1:])
            # A later acquisition does not steal the prepared receipt.
            lab.open_switch();lab.on_model_inputs_delivered()
            self.assertEqual(lab._received_meters[rid],{'voltmeter','ammeter'})
            self.assertNotIn(lab.readings[-1]['reading_id'],lab._received_meters)

if __name__=='__main__':unittest.main()
