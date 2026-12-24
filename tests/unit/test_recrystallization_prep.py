"""Conservation, physical limits and route freedom for the new solid contract."""
import copy
import tempfile
import unittest
from phybench.tasks.recrystallization_prep import robot_free as api

class RecrystallizationPrepTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
    def lab(self,seed=0,level='L1'):
        return api.create_lab(seed=seed,difficulty=level,output_dir=self.tmp.name)

    def test_reference_material_and_sample_conservation_all_declared_levels(self):
        for level in self.lab().difficulties:
            lab=self.lab(level=level);api.reference_solve(lab)
            self.assertTrue(api.evaluate_episode(lab,lab.submitted_answer)['passed'])
            self.assertLessEqual(lab._calls,200)
            self.assertAlmostEqual(lab.feed_remaining+sum(b['feed_mass'] for b in lab.batches),2.)
            for b in lab.batches:
                samples=[s for s in lab.samples if s['batch_id']==b['id']]
                self.assertAlmostEqual(b['target']+b['waste_target']+sum(s['target'] for s in samples),b['feed_mass']*lab._model.target_fraction)
                self.assertAlmostEqual(b['impurity']+b['waste_impurity']+sum(s['impurity'] for s in samples),b['feed_mass']*(1-lab._model.target_fraction))

    def test_optional_report_and_stale_readings_do_not_override_actual_product(self):
        lab=self.lab();api.reference_solve(lab);bid=lab.submitted_answer['batch_id']
        for notes in (None,False,{},'wrong',123):
            self.assertTrue(api.evaluate_episode(lab,{'batch_id':bid,'measurements':notes,'reasoning':notes})['passed'])
        b=lab.batches[bid];b['target']*=.3
        self.assertFalse(api.evaluate_episode(lab,lab.submitted_answer)['passed'])

    def test_each_actual_quality_gate_is_independent(self):
        lab=self.lab();api.reference_solve(lab);bid=lab.submitted_answer['batch_id'];old=copy.deepcopy(lab.batches[bid])
        for changes,gate in (({'phase':'loaded'},'dry_product'),({'impurity':.2},'purity'),
                             ({'target':.3},'original_target_recovery')):
            lab.batches[bid]=copy.deepcopy(old);lab.batches[bid].update(changes)
            r=api.evaluate_episode(lab,lab.submitted_answer)
            self.assertIn(gate,r['failed_gates']);self.assertFalse(r['passed'])

    def test_solvent_and_invalid_controls_are_atomic(self):
        lab=self.lab();bid=lab.load_batch(.1,'methanol')['observation']['batch_id']
        before=copy.deepcopy(lab.truth())
        for value in (True,float('nan'),float('inf'),-1,18.01):
            self.assertFalse(lab.add_solvent(bid,value)['success']);self.assertEqual(before,lab.truth())
        self.assertFalse(lab.load_batch(1e9,'methanol')['success'])

    def test_washing_is_repeatable_and_drying_does_not_require_it(self):
        def collect(lab):
            lab.load_batch(.1,'methanol');lab.add_solvent(0,1.)
            lab.heat_batch(0,60);lab.hot_filter(0);lab.cool_batch(0,20);lab.collect_crystals(0)
        a,b,c=self.lab(),self.lab(),self.lab()
        for lab in (a,b,c):collect(lab)
        self.assertTrue(c.dry_crystals(0,10)['success'])
        a.wash_crystals(0,.1);a.wash_crystals(0,.2);b.wash_crystals(0,.3)
        self.assertAlmostEqual(a.batches[0]['target'],b.batches[0]['target'])
        self.assertAlmostEqual(a.batches[0]['impurity'],b.batches[0]['impurity'])

    def test_solvent_alternative_and_feedback_ablation(self):
        for solvent in ('methanol','toluene'):
            lab=self.lab(level='L4');api.reference_solve(lab,solvent=solvent)
            self.assertTrue(api.evaluate_episode(lab,lab.submitted_answer)['passed'])
        lab=self.lab();api.reference_solve(lab,ignore_feedback=True)
        self.assertFalse(api.evaluate_episode(lab,lab.submitted_answer)['passed'])
