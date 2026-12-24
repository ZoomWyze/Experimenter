import copy,unittest
import numpy as np
from tests.unit.pair_fractionation_membrane_cases import PairContract
from phybench.tasks.membrane_transport_identification.model import advance,steady
from phybench.tasks.membrane_transport_identification.display import lines
from phybench.tasks.membrane_transport_identification.contract import HOLDOUT
class MembraneContract(PairContract,unittest.TestCase):
    task='membrane_transport_identification'
    def test_public_contract_names_experiment_first_acquisition_repeat(self):
        evidence=self.lab().public_setup()['evidence']
        self.assertIn('experiment first acquisition',evidence)
        self.assertIn('independent different-fresh-coupon repeats',evidence)
    def test_mass_salt_integrals_and_history(self):
        p=[2.3,.35,23,.035,.55];c=dict(pressure=18.,crossflow=.1,feed=40.)
        whole,z=advance(p,0.,duration=1.,**c);a,z1=advance(p,0.,duration=.5,**c);b,z2=advance(p,z1,duration=.5,**c)
        np.testing.assert_allclose(z,z2,atol=1e-12);self.assertAlmostEqual(whole[0],a[0]+b[0],places=10)
        self.assertAlmostEqual(whole[0]*whole[1],a[0]*a[1]+b[0]*b[1],places=10)
        _,z3=advance(p,z,pressure=4.,crossflow=.1,feed=0.,duration=1.);self.assertEqual(z,z3)
        for p in ([1,.1,8,0,0],[4,.8,50,.07,1.5]):
            for pressure in (4,20):
                j,cp=steady(p,0,pressure,.05,50);self.assertGreater(j,0);self.assertTrue(0<=cp<=50)
    def test_invalid_inputs_preserve_state(self):
        lab=self.lab();lab.state_hypothesis('test');lab.install_coupon();lab.load_feed(40)
        before=copy.deepcopy(lab.scene_state());self.assertFalse(lab.acquire(float('nan'))['success']);self.assertEqual(before,lab.scene_state())
        self.assertFalse(lab.calculate_response([2,.3,20,0,.5],[])['success'])
    def test_same_coupon_low_pressure_flow_contrast_and_high_pressure_exclusion(self):
        # Exercise the public contract, not the inverse reference's preferred design.
        for stressed,omit_prefix in ((False,False),(True,False),(False,True)):
            lab=self.lab(seed=24);rows=[]
            def call(name,**kw):
                result=getattr(lab,name)(**kw);self.assertTrue(result['success'],result)
                if name=='acquire':rows.extend(result['observation']['readings'])
            call('state_hypothesis',statement='Flow contrasts distinguish polarization from intrinsic transport.')
            call('install_coupon');call('load_feed',concentration=0);call('set_pressure',pressure=6)
            call('set_crossflow',crossflow=.1);call('acquire',duration=.5)
            call('install_coupon');call('acquire',duration=.5)
            call('install_coupon')
            if stressed:call('set_pressure',pressure=18)
            call('acquire',duration=.2)
            prefix_ids={r['reading_id'] for r in rows[-6:]}
            call('load_feed',concentration=25);call('set_pressure',pressure=8)
            call('acquire',duration=.5);call('set_crossflow',crossflow=.25);call('acquire',duration=.5)
            call('install_coupon');call('load_feed',concentration=0);call('set_pressure',pressure=18)
            call('acquire',duration=.2);call('acquire',duration=.5);call('set_pressure',pressure=6);call('acquire',duration=.5)
            truth=lab.truth();p=[truth[k] for k in ('A0','B0','k0','chi','tau')];z=0.;pred=[]
            for c in HOLDOUT:
                y,z=advance(p,z,**c);pred.extend(y.tolist())
            call('commit_prediction',mechanism=truth['mechanism'],parameters=p,predictions=pred)
            call('install_coupon');call('load_feed',concentration=35)
            for c in HOLDOUT:
                call('set_pressure',pressure=c['pressure']);call('set_crossflow',crossflow=c['crossflow']);call('acquire',duration=c['duration'])
            if omit_prefix:rows=[r for r in rows if r['reading_id'] not in prefix_ids]
            result=lab.submit(rows,'Complete low-pressure flow contrast and separate pressure history.')
            evaluated=self.evaluate(lab,lab.submitted_answer)
            self.assertEqual(evaluated['passed'],not(stressed or omit_prefix),evaluated['failed_gates'])
            if stressed or omit_prefix:self.assertIn('transport_design',evaluated['failed_gates'])
    def test_display_mapping_and_quality_gradient(self):
        lab=self.lab();self.reference(lab);state=lab.scene_state();formatted=lines(state)
        last={r['instrument']:r['value'] for r in state['displayed']}
        self.assertIn(f"{last['collection_mass']:.3f} g",formatted['chemistry_balance'])
        truth=lab.truth();scores=[]
        original=copy.deepcopy(lab.lock)
        for fraction in (0.,.5,.95):
            lab.lock=copy.deepcopy(original)
            for j,k in enumerate(('A0','B0','k0')):lab.lock['parameters'][j]=truth[k]*(1+fraction*(.15 if j==2 else .1))
            r=self.evaluate(lab,lab.submitted_answer);self.assertTrue(r['passed'],r['failed_gates']);scores.append(r['score']);self.assertEqual(r['score_components'],{})
        self.assertEqual(scores,[1.,1.,1.])
if __name__=='__main__':unittest.main()
