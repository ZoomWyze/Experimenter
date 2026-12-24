"""Current ammeter final-result acceptance, replacing historical evidence gates."""
import unittest
from tests.unit import test_diagnosis_first_two_result_only as helpers
from tests.unit.test_diagnosis_first_two_result_only import answer_for,restore
class AmmeterCalibrationFaultGateTests(unittest.TestCase):
    def test_no_evidence_gate_and_actual_repair_required(self):
        helper=helpers.DiagnosisResultOnlyTests();self.addCleanup(helper.doCleanups)
        lab=helper.lab('ammeter_calibration_fault','L3');answer=answer_for(lab)
        self.assertFalse(helper.evaluate(lab,answer)['passed'])
        restore(lab);answer['measurements']=[]
        self.assertTrue(helper.evaluate(lab,answer)['passed'])
    def test_wrong_fault_is_rejected(self):
        helper=helpers.DiagnosisResultOnlyTests();self.addCleanup(helper.doCleanups)
        lab=helper.lab('ammeter_calibration_fault','L4');answer=answer_for(lab);restore(lab)
        answer['fault_type']='none'
        self.assertFalse(helper.evaluate(lab,answer)['passed'])
