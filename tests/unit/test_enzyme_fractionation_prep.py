import unittest
import numpy as np
from tests.unit.pair_fractionation_membrane_cases import PairContract
from phybench.tasks.enzyme_fractionation_prep.model import Model,Batch,split_phase,salt_mass,saturation,MW
from phybench.tasks.enzyme_fractionation_prep.display import lines
class FractionationContract(PairContract,unittest.TestCase):
    task='enzyme_fractionation_prep'
    def test_phase_salt_protein_volume_conservation(self):
        m=Model(0,'L3');b=Batch(20,m.initial.copy());g=salt_mass(b.volume,b.salt,4,.6);b.volume+=g*.54;b.salt+=g/MW*1000
        self.assertAlmostEqual(saturation(b.volume,b.salt,4),.6)
        a,p=split_phase(m,b);np.testing.assert_allclose(a.protein+p.protein,b.protein,atol=1e-12)
        self.assertAlmostEqual(a.volume+p.volume,b.volume);self.assertAlmostEqual(a.salt+p.salt,b.salt)
    def test_dialysis_conserves_salt_and_invalid_inputs(self):
        lab=self.lab();lab.state_hypothesis('test');o=lab.aliquot('feed',1)['observation'];b=o['batch_id'];lab.add_salt(b,.2)
        old=lab.batches[b].salt;oldp=lab.batches[b].protein.copy();lab.load_dialysis(b);lab.replace_bath(100);lab.wait_dialysis(15)
        self.assertAlmostEqual(lab.batches[b].salt+lab.dialysis['bath_salt'],old)
        np.testing.assert_equal(lab.batches[b].protein,oldp);self.assertLess(lab.batches[b].salt,old)
        self.assertFalse(lab.take_sample(b)['success']);lab.recover_dialysis()
        oldv=lab.batches[b].volume;self.assertFalse(lab.add_buffer(b,100)['success']);self.assertEqual(lab.batches[b].volume,oldv)
    def test_assay_not_repeat_and_display_mapping(self):
        lab=self.lab();lab.state_hypothesis('test');s=lab.take_sample('feed')['observation']['sample_id'];lab.assay(s);n=len(lab.reference_readings());lab.assay(s)
        self.assertEqual(len(lab.reference_readings()),n)
        f=lines(lab.scene_state());self.assertTrue(f['assay'][0].startswith('protein '))
    def test_fixed_temperature_fails_some_l3_variants(self):
        good={Model(seed,'L3').good for seed in range(20)};self.assertEqual(good,{0,1})
        for seed in range(20):
            m=Model(seed,'L3');bad=4 if m.good else 20;self.assertLess(m.thresholds(bad)[2]-m.thresholds(bad)[0],.051)
    def test_old_route_and_plan_notes_do_not_change_acceptance(self):
        lab=self.lab();before=self.reference(lab)
        self.assertTrue(before['passed'])
        self.assertIsNone(lab.lock)
        lab.lock=dict(predicted_purity=0,predicted_recovery=0)
        lab.batches[lab.product].route=[]
        self.assertTrue(self.evaluate(lab,dict(measurements='wrong',reasoning=False))['passed'])

    def test_main_feed_processing_does_not_require_plan_or_pilot(self):
        lab=self.lab()
        self.assertTrue(lab.set_temperature('feed',12)['success'])
        self.assertTrue(lab.add_salt('feed',.1)['success'])
        self.assertTrue(lab.centrifuge('feed')['success'])
        help=lab.public_setup()
        self.assertNotIn('evidence',help)
        self.assertIn('optional note',help['validation'])

    def test_three_physically_prepared_quality_margins(self):
        scores=[]
        for final_buffer in (2.2,3.,3.7):
            lab=self.lab();original=lab.add_buffer
            def changed(batch_id,volume_ml):
                return original(batch_id,final_buffer if volume_ml==3. else volume_ml)
            lab.add_buffer=changed
            r=self.reference(lab);self.assertTrue(r['passed'],r['failed_gates'])
            scores.append(r['score']);self.assertEqual(r['score_components'],{})
        self.assertEqual(scores,[1.,1.,1.])
if __name__=='__main__':unittest.main()
