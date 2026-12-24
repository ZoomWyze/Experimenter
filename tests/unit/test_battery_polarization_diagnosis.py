"""Task contract, public information and actual scientific state checks."""
import unittest
from tests.unit.research_pilot_cases import PilotContractCases
class BatteryPolarizationDiagnosisTests(PilotContractCases, unittest.TestCase):
    task_id='battery_polarization_diagnosis'
    def acquire(self,lab):return lab.pulse(1.,60.)
    def corrupt(self,lab,answer):answer['fault']='cell' if answer['fault']=='connector' else 'connector'

    def unobserved_fixture(self,lab):
        m=lab._model;self.assertTrue(lab.replace_module(m.fault)['success'])
        return dict(fault=m.fault,response_model={'constants':dict(ocv=m.ocv,rs=m.rs,rp=m.rp,tau=m.tau,rq=m.rq,slow=m.tau_slow,power=m.relaxation_power,scale=m.current_scale or 1),
            'steps':[{'name':'drive','expression':'current_a' if m.current_scale is None else 'scale*log(current_a/scale+sqrt(1+(current_a/scale)**2))'},{'name':'speed','expression':'1' if m.current_scale is None else 'sqrt(1+(current_a/scale)**2)'}, {'name':'prior_drive','expression':'conditioning_a' if m.current_scale is None else 'scale*log(conditioning_a/scale+sqrt(1+(conditioning_a/scale)**2))'}, {'name':'prior_speed','expression':'1' if m.current_scale is None else 'sqrt(1+(conditioning_a/scale)**2)'}, {'name':'initial','expression':'rp*prior_drive*(1-exp(-conditioning_s*prior_speed/tau))*exp(-rest_s/tau)'}],
            'outputs':{'voltage_v':'ocv-current_a*rs-rp*drive*(1-exp(-time_s*speed/tau))-current_a*rq*(1-exp(-(time_s/slow)**power))-initial*exp(-time_s*speed/tau)-rq*conditioning_a*(exp(-((time_s+rest_s)/slow)**power)-exp(-((time_s+rest_s+conditioning_s)/slow)**power))'}})
    def test_noncomputable_domain_result_does_not_freeze(self):
        lab=self.lab();a=self.unobserved_fixture(lab)
        a['response_model']['outputs']['voltage_v']='1/time_s'
        a['measurement_assessment']={'anomaly_detected':False,'affected_readings':[]}
        self.assertFalse(lab.submit(**a)['success']);self.assertIsNone(lab.submitted_answer)
    def test_second_replacement_is_rejected(self):
        lab=self.lab();self.assertTrue(lab.replace_module('cell')['success'])
        self.assertFalse(lab.replace_module('connector')['success'])
        self.assertEqual(lab._model.replacement,'cell')
