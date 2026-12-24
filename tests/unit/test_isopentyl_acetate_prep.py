"""Scientific invariants and adversarial evidence regressions, not renderer claims."""
import copy
import random
import tempfile
import unittest
from pathlib import Path
import numpy as np
from phybench.tasks.isopentyl_acetate_prep.robot_free import create_lab,create_visual_lab,reference_solve,evaluate_episode
from phybench.tasks.isopentyl_acetate_prep.model import MW,STOICH,Batch,react,extent_at_equilibrium

class IsopentylTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.labs = {}
        for level in create_lab(seed=0,output_dir=cls.tmp.name).difficulties:
            lab = create_lab(seed=0,difficulty=level,output_dir=Path(cls.tmp.name)/level)
            reference_solve(lab)
            cls.labs[level] = lab

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def fresh(self,level='L1'):
        return create_lab(seed=0,difficulty=level,output_dir=Path(self.tmp.name)/'fresh')

    def test_reference_and_conserved_material(self):
        # Reaction conserves atoms, not each reactant's molecule count.
        atoms = np.array([[2,5,7,0,0],[4,12,14,2,2],[2,1,2,1,4],[0,0,0,0,1]])
        self.assertTrue(np.all(atoms @ STOICH == 0))
        self.assertAlmostEqual(float(MW @ STOICH),0,places=10)
        for level,lab in self.labs.items():
            self.assertTrue(evaluate_episode(lab,lab.submitted_answer)['passed'],level)
            total = lab.waste.copy()
            for b in lab.batches.values():
                self.assertTrue(np.all(b.moles >= -1e-12))
                total += b.moles
            for sample in lab.samples.values():
                if sample['kind'] != 'standard':
                    total += sample['moles']
            np.testing.assert_allclose(atoms @ total,atoms @ (lab._model.initial+lab.added),rtol=0,atol=2e-11)
            self.assertLessEqual(lab._calls,200)

    def test_equilibrium_boundary_and_long_time(self):
        for k in (.85,1.25,3.5,4.5):
            for water in (.003,.018):
                b=Batch(np.array([.16,.16,0.,water,.0015]))
                mass=b.mass
                react(b,k,6.,120)
                self.assertGreaterEqual(float(b.moles.min()),0)
                self.assertAlmostEqual(b.mass,mass,places=10)
                a,al,e,w=b.moles[:4]
                self.assertAlmostEqual(e*w/(a*al),k,places=6)
                self.assertAlmostEqual(extent_at_equilibrium(b.moles,k),0,places=8)

    def test_optional_conclusions_and_evidence_cannot_reject_a_good_product(self):
        for level,lab in self.labs.items():
            for answer in ({},{'measurements':False,'reasoning':123,'ester_percent':'wrong','ester_yield_percent':{}},
                           {'measurements':[{'invented':True}]}):
                r=evaluate_episode(lab,dict(answer,measurement_assessment=lab.submitted_answer['measurement_assessment']))
                self.assertTrue(r['passed'],(level,r['failed_gates']))
                self.assertIsNone(r['outcome']['evidence_sufficient'])

    def test_each_quality_limit_is_independent(self):
        lab=self.labs['L1']
        original=lab.batches['product'].moles.copy()
        try:
            for component,amount,gate in [(0,.001,'acid_value'),(3,.01,'water'),(1,.02,'ester_purity')]:
                lab.batches['product'].moles=original.copy()
                lab.batches['product'].moles[component]+=amount
                r=evaluate_episode(lab,lab.submitted_answer)
                self.assertFalse(r['details']['individual_limits'][gate])
                self.assertFalse(r['passed'])
        finally:
            lab.batches['product'].moles=original

    def test_notes_and_characterization_order_do_not_control_success(self):
        lab=self.labs['L1'];old=copy.deepcopy(lab.plan)
        try:
            lab.plan={'predicted_ester_percent':-100,'sequence':1000}
            lab.batches['product'].revision+=1
            self.assertTrue(evaluate_episode(lab,{'measurement_assessment':lab.submitted_answer['measurement_assessment']})['passed'])
        finally:
            lab.plan=old;lab.batches['product'].revision-=1

    def test_same_science_pairs_and_changed_composition_response(self):
        for seed in range(15):
            labs=[create_lab(seed=seed,output_dir=self.tmp.name,difficulty=k) for k in ('L1','L2','L3','L4')]
            for a,b in ((labs[0],labs[1]),(labs[2],labs[3])):
                self.assertEqual(a.truth(),b.truth())
                for dose in (0.,.3,.6):
                    n=a._model.initial.copy();n[0]+=dose
                    self.assertEqual(a._model.equilibrium_constant(n),b._model.equilibrium_constant(n))
            model=labs[2]._model;n=model.initial.copy();low=model.equilibrium_constant(n);n[0]+=.5
            self.assertLess(model.equilibrium_constant(n),low)
            self.assertEqual(len({str(x.public_setup()) for x in labs}),1)

    def test_main_operations_do_not_require_a_plan_or_scouting(self):
        lab=self.fresh();self.assertIsNone(lab.plan)
        self.assertTrue(lab.react('feed',10)['success'])
        self.assertTrue(lab.add_acid('feed',.01)['success'])
        self.assertTrue(lab.react('feed',10)['success'])
        self.assertTrue(lab.wash(10)['success'])

    def test_hypothesis_order(self):
        lab=self.labs['L1'];old=lab._transcript
        lab._transcript=[r for r in old if r.get('name')!='state_hypothesis']
        try:
            r=evaluate_episode(lab,lab.submitted_answer)
            self.assertTrue(r['passed'])
        finally:lab._transcript=old

    def test_invalid_operations_are_atomic_and_budgeted(self):
        lab=self.fresh();initial=lab.batches['feed'].moles.copy()
        for value in (True,float('nan'),float('inf'),-1,100):
            self.assertFalse(lab.aliquot(value)['success'])
            np.testing.assert_array_equal(lab.batches['feed'].moles,initial)
        self.assertEqual(lab._calls,5)
        self.assertFalse(lab.set_heater('false')['success'])
        self.assertTrue(lab.submit([],float('nan'),20,'x')['success'])
        self.assertFalse(evaluate_episode(lab,lab.submitted_answer)['passed'])

    def test_visual_replies_have_identity_but_no_display_values(self):
        lab=create_visual_lab(seed=0,output_dir=Path(self.tmp.name)/'visual')
        s=lab.take_sample('standard')['observation']['sample_id']
        r=lab.assay(s)
        self.assertTrue(all('value' not in row for row in r['observation']['readings']))
        self.assertEqual(lab.capture_request('assay',{'sample_id':s},r)['view'],'analysis')
        n=len(lab._displayed);lab.assay(s)
        self.assertEqual(len(lab._displayed),n)

    def test_random_and_textbook_observations_cannot_replace_operations(self):
        # The full 300-seed/level control is retained in the development evidence;
        # this small deterministic regression guards its causal failure mode.
        for level in self.labs:
            for seed in (0,17,299):
                lab=create_lab(seed=seed,difficulty=level,output_dir=Path(self.tmp.name)/f'guess-{level}-{seed}')
                rng=random.Random(seed)
                for value in (rng.uniform(0,100),98.):
                    answer=dict(measurements=[dict(reading_id='0',instrument='gc_ester',value=value,unit='area')],
                                ester_percent=value,ester_yield_percent=75.,reasoning='Invented measurement without physical operations')
                    result=evaluate_episode(lab,answer)
                    self.assertFalse(result['passed'])
                    self.assertTrue(result['failed_gates'])

    def test_feasible_product_quality_is_not_a_binary_ceiling(self):
        from phybench.tasks.isopentyl_acetate_prep.reference import solve
        scores=[]
        for retained in (1.,.97,.94):
            lab=create_lab(seed=0,difficulty='L1',output_dir=Path(self.tmp.name)/f'quality-{retained}')
            from phybench.robot_free.current_reference import current_reference
            current_reference(solve)(lab,retain_fraction=retained)
            result=evaluate_episode(lab,lab.submitted_answer)
            self.assertTrue(result['passed'])
            scores.append(result['score'])
        self.assertEqual(scores,[1.,1.,1.])

if __name__=='__main__':unittest.main()
