"""Task contract, public information and actual scientific state checks."""
import unittest
import math
from tests.unit.research_pilot_cases import PilotContractCases
class BellCorrelationIdentificationTests(PilotContractCases, unittest.TestCase):
    task_id='bell_correlation_identification'
    def acquire(self,lab):return lab.acquire()
    def corrupt(self,lab,answer):answer['chsh_max']=0.

    def unobserved_fixture(self,lab):
        m=lab._model
        return dict(chsh_max=lab.truth()['chsh_max'],response_model={'constants':dict(v=m.visibility,amp=math.sin(2*m.entanglement_angle),offset=m.phase_offset,w=m.weight,s1=m.spectral_scales[0],s2=m.spectral_scales[1],r=m.rotation_deg),
            'steps':[{'name':'a','expression':'alpha_deg*pi/90'},{'name':'b','expression':'(beta_deg-r)*pi/90'},{'name':'p','expression':'phase_deg*pi/180'},{'name':'c','expression':'retardance_deg*pi/180'},
                     {'name':'f1','expression':'cos(a)*cos(b)*cos(s1*c)+amp*sin(a)*(cos(s1*p+offset)*sin(b)-sin(s1*p+offset)*sin(s1*c)*cos(b))'},
                     {'name':'f2','expression':'cos(a)*cos(b)*cos(s2*c)+amp*sin(a)*(cos(s2*p+offset)*sin(b)-sin(s2*p+offset)*sin(s2*c)*cos(b))'}],
            'outputs':{'correlation':'v*(w*f1+(1-w)*f2)'}})
    def test_noncomputable_domain_result_does_not_freeze(self):
        lab=self.lab();a=self.unobserved_fixture(lab)
        a['response_model']['outputs']['correlation']='1/beta_deg'
        a['measurement_assessment']={'anomaly_detected':False,'affected_readings':[]}
        self.assertFalse(lab.submit(**a)['success']);self.assertIsNone(lab.submitted_answer)
