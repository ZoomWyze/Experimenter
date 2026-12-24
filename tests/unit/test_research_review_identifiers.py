"""Correct redundant public identifiers must neither harm nor bypass review."""
import copy
import tempfile
import unittest
import importlib
from phybench.core.measurement_diagnosis import correct
from phybench.robot_free.isolation import public_tools


class ResearchReviewIdentifierTests(unittest.TestCase):
    def test_extra_correct_event_is_equivalent_but_wrong_or_invented_is_not(self):
        for task,operation in [('bell_correlation_identification','acquire'),('solid_state_spinel_preparation','assay_stock'),('battery_polarization_diagnosis','measure_ocv')]:
            api=importlib.import_module('phybench.tasks.'+task+'.robot_free')
            with tempfile.TemporaryDirectory() as tmp:
                lab=api.create_lab(seed=0,difficulty='L4',output_dir=tmp)
                for _ in range(6):
                    getattr(lab,operation)(**({'stock':'mgo'} if operation=='assay_stock' else {'exposure_s':30} if operation=='acquire' else {}))
                targets=lab.private_measurement_targets();self.assertEqual(len(targets),1)
                report={'anomaly_detected':True,'affected_readings':copy.deepcopy(targets)}
                self.assertTrue(correct(lab,{'measurement_assessment':report}))
                observation=report['affected_readings'][0]['observation']
                row=next(r for r in lab._displayed if r['reading_id']==observation['reading_id'])
                observation['event_id']=row['event_id']
                self.assertTrue(correct(lab,{'measurement_assessment':report}))
                event_only=copy.deepcopy(report)
                event_only['affected_readings'][0]['observation']={'event_id':row['event_id']}
                self.assertTrue(correct(lab,{'measurement_assessment':event_only}))
                for bad in ({**observation,'event_id':'e9999'},{**observation,'invented':'x'},{'reading_id':'99999'},{}):
                    changed=copy.deepcopy(report);changed['affected_readings'][0]['observation']=bad
                    self.assertFalse(correct(lab,{'measurement_assessment':changed}),(task,bad))
                self.assertNotIn('canonical_measurement_observation',public_tools(lab))

    def test_duplicate_and_wrong_quantity_still_fail(self):
        from phybench.tasks.solid_state_spinel_preparation.robot_free import create_lab
        with tempfile.TemporaryDirectory() as tmp:
            lab=create_lab(seed=0,difficulty='L4',output_dir=tmp)
            for _ in range(6):lab.assay_stock('mgo')
            item=lab.private_measurement_targets()[0]
            for rows in ([item,item],[{**item,'quantity':'alumina_peak'}]):
                self.assertFalse(correct(lab,{'measurement_assessment':{'anomaly_detected':True,'affected_readings':rows}}))

    def test_known_reading_accepts_consistent_receipt_context_only(self):
        from phybench.tasks.viscoelastic_recovery_identification.robot_free import create_lab
        from phybench.core.measurement_diagnosis import targets
        with tempfile.TemporaryDirectory() as tmp:
            lab = create_lab(seed=107, difficulty='L2', output_dir=tmp)
            lab.set_force(.6)
            for _ in range(8):
                lab.acquire()
                if targets(lab):
                    break
            item = copy.deepcopy(targets(lab)[0])
            row = next(r for r in lab._displayed
                       if r['reading_id'] == item['observation']['reading_id'])
            item['observation'].update(event_id=row['event_id'],
                                       specimen_id=row['specimen_id'],
                                       value=row['value'])
            answer = {'measurement_assessment': {
                'anomaly_detected': True, 'affected_readings': [item]}}
            self.assertTrue(correct(lab, answer))
            for key, value in (('event_id', 'invented'),
                               ('specimen_id', '999'),
                               ('value', row['value'] + 1)):
                changed = copy.deepcopy(answer)
                changed['measurement_assessment']['affected_readings'][0]['observation'][key] = value
                self.assertFalse(correct(lab, changed), (key, value))

    def test_assay_receipt_identity_aliases_are_consistent(self):
        from phybench.tasks.coupled_assay_diagnosis.robot_free import create_lab
        from phybench.core.measurement_diagnosis import targets
        with tempfile.TemporaryDirectory() as tmp:
            lab = create_lab(seed=107, difficulty='L2', output_dir=tmp)
            lab.set_reporter(1.)
            lab.prepare_sample('reaction', .5)
            lab.start_assay(1.)
            lab.acquire(20., sample_times_s=[0., 5., 10., 15., 20.])
            item = copy.deepcopy(targets(lab)[0])
            row = next(r for r in lab._displayed
                       if r['reading_id'] == item['observation']['reading_id'])
            item['observation'].update(
                event_id=str(row['event']), sample_id=row['sample_id'],
                reading_index=row['point'], value=row['value'])
            answer = {'measurement_assessment': {
                'anomaly_detected': True, 'affected_readings': [item]}}
            self.assertTrue(correct(lab, answer))
            item['observation']['sample_id'] = 999
            self.assertFalse(correct(lab, answer))
