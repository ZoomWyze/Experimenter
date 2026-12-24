"""Independent physical outputs, instrument events and no process acceptance gates."""
import copy
import importlib
from pathlib import Path
import tempfile
import unittest
import numpy as np
from phybench.tasks import BUILTIN_TASKS

class PreparationRemediationTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)

    def lab(self,task,level='L4',seed=3,visual=False):
        api=importlib.import_module('phybench.tasks.'+task+'.robot_free')
        return (api.create_visual_lab if visual else api.create_lab)(seed=seed,difficulty=level,output_dir=self.tmp.name)

    def solve_unsubmitted(self,task,level='L4',seed=3):
        api=importlib.import_module('phybench.tasks.'+task+'.robot_free')
        from phybench.robot_free.current_reference import ReferenceSession
        from phybench.robot_free.reference_review import observation_review
        from phybench.core.observation_review import private_report
        lab=self.lab(task,level,seed);session=ReferenceSession(lab)
        api.reference_solve.__wrapped__(session)
        answer=copy.deepcopy(session.draft)
        answer['measurement_assessment']=private_report(observation_review(lab,answer))
        return lab,api,answer

    def test_buffer_ph_alone_is_insufficient_and_capacity_is_actual_retained_state(self):
        lab,api,answer=self.solve_unsubmitted('buffer_prep')
        b=lab._current();self.assertGreater(b['extra_water_ml'],0.)
        self.assertTrue(api.evaluate_episode(lab,answer)['passed'])
        without=copy.deepcopy(lab);without._current()['extra_water_ml']=0.
        result=api.evaluate_episode(without,answer)
        self.assertNotIn('target_reached',result['failed_gates'])
        self.assertIn('buffer_capacity',result['failed_gates'])
        # A stale, correct-looking display cannot rescue the changed liquid.
        b['extra_water_ml']=0.;b['capacity_display']=lab._model.target_capacity
        self.assertIn('buffer_capacity',api.evaluate_episode(lab,answer)['failed_gates'])

    def test_native_activity_is_not_mass_or_salt_gate_and_specimen_replay_is_fixed(self):
        lab,api,answer=self.solve_unsubmitted('enzyme_fractionation_prep')
        self.assertTrue(api.evaluate_episode(lab,answer)['passed'])
        b=lab.batches[lab.product]
        initial=b.protein.copy()
        # Below the old 5% salt gate, but native catalysis is suppressed.
        b.salt=.04*b.volume*(3900+8.75*25.)/1000
        r=api.evaluate_episode(lab,answer)
        self.assertNotIn('residual_salt',r['failed_gates'])
        self.assertIn('native_specific_activity',r['failed_gates'])
        self.assertIn('original_activity_recovery',r['failed_gates'])
        np.testing.assert_array_equal(initial,b.protein)
        sid=lab.take_sample(lab.product)['observation']['sample_id']
        self.assertTrue(lab.assay_native_activity(sid)['success'])
        value=lab.reference_readings()[-1]['value']
        b.salt=0.
        lab.assay_native_activity(sid)
        self.assertEqual(value,lab.reference_readings()[-1]['value'])
        new=lab.take_sample(lab.product)['observation']['sample_id'];lab.assay_native_activity(new)
        self.assertAlmostEqual(lab.reference_readings()[-1]['value'],100.,delta=.1)

    def test_residual_solvent_is_independent_of_purity_and_elapsed_time(self):
        lab,api,answer=self.solve_unsubmitted('recrystallization_prep')
        self.assertTrue(api.evaluate_episode(lab,answer)['passed'])
        bid=answer['batch_id'];b=lab.batches[bid]
        solid=b['target']+b['impurity'];purity=b['target']/solid
        b['residual_solvent_g']=solid*.01/.99;b['dry_minutes']=999.
        result=api.evaluate_episode(lab,answer)
        self.assertIn('residual_solvent',result['failed_gates'])
        self.assertNotIn('purity',result['failed_gates'])
        self.assertEqual(purity,b['target']/(b['target']+b['impurity']))
        self.assertTrue(lab.dry_crystals(bid,45.)['success'])
        self.assertLess(b['residual_solvent_g']/solid,.002)
        sid=lab.take_product_sample(bid)['observation']['sample_id']
        lab.assay_residual_solvent(sid);reading=lab.reference_readings()[-1]['value']
        b['residual_solvent_g']=0.;lab.assay_residual_solvent(sid)
        self.assertEqual(reading,lab.reference_readings()[-1]['value'])

    def test_product_boundaries_include_exact_threshold_and_reject_real_excess(self):
        lab,api,answer=self.solve_unsubmitted('recrystallization_prep')
        b=lab.batches[answer['batch_id']];mass=b['target']+b['impurity']
        for value,passed in ((.002,True),(.002+1e-7,False)):
            b['residual_solvent_g']=mass*value/(1-value)
            self.assertEqual(api.evaluate_episode(lab,answer)['passed'],passed)
        lab,api,answer=self.solve_unsubmitted('enzyme_fractionation_prep')
        b=lab.batches[lab.product]
        # Isolate native specific activity boundary from active recovery.
        b.protein[0]=.9*lab._model.initial[0];b.protein[1:]=0.
        for activity,passed in ((80.,True),(80.-1e-5,False)):
            salt=(100/activity-1)/lab._model.inhibition
            b.salt=salt*b.volume*(3900+8.75*25.)/1000
            self.assertEqual(api.evaluate_episode(lab,answer)['passed'],passed)

    def test_new_instrument_schemas_and_visual_replies_preserve_the_modality_boundary(self):
        from phybench.studio.catalog import TASKS
        for task,name,arguments in (
            ('buffer_prep','measure_capacity',{}),
            ('enzyme_fractionation_prep','assay_native_activity',{'sample_id':'sample0'}),
            ('recrystallization_prep','assay_residual_solvent',{'sample_id':0})):
            self.assertIn(name,{tool['name'] for tool in TASKS[task].tools})
            lab=self.lab(task,visual=True)
            if task=='buffer_prep':lab.prepare_beaker()
            elif task=='enzyme_fractionation_prep':lab.take_sample('feed')
            else:
                # Explicit instrument specimen oracle, not a physical strategy.
                lab.samples.append(dict(id=0,batch_id=0,residual_solvent_fraction=.00123))
            response=getattr(lab,name)(**arguments)
            self.assertTrue(response['success'])
            self.assertNotIn('capacity_mmol_l_ph',response['observation'])
            self.assertTrue(all('value' not in row for row in response['observation'].get('readings',[])))
            capture=lab.capture_request(name,arguments,response)
            self.assertIsNotNone(capture)

    def test_target_families_are_public_and_match_on_both_axes(self):
        for task in ('batch_distillation_prep','protein_working_solution_prep','spectral_mixture_prep','buffer_prep'):
            for seed in (0,3,71,917):
                setups=[self.lab(task,level,seed).public_setup() for level in ('L1','L2','L3','L4')]
                self.assertTrue(all(row==setups[0] for row in setups),task)
        concentrations={self.lab('protein_working_solution_prep',seed=seed).public_setup()['target_mg_ml'] for seed in range(20)}
        self.assertGreater(max(concentrations)-min(concentrations),.08)

    def test_old_ph530_recipe_cannot_solve_the_shifted_extraction_family(self):
        from phybench.tasks.acid_base_liquid_liquid_extraction import robot_free as api
        passed=[]
        for seed in range(30):
            lab=self.lab('acid_base_liquid_liquid_extraction',seed=seed)
            for _ in range(3):
                lab.set_ph(5.3);lab.add_solvent(10.);lab.equilibrate(10);lab.separate('product')
            from phybench.core.measurement_diagnosis import targets
            affected=targets(lab)
            from tools.evaluation.audit_identification_result_only import submit_native_answer
            submit_native_answer(lab,dict(measurement_assessment=dict(anomaly_detected=bool(affected),affected_readings=affected)))
            passed.append(api.evaluate_episode(lab,lab.submitted_answer)['passed'])
        self.assertFalse(all(passed));self.assertTrue(any(passed))

    def test_final_good_products_accept_bad_optional_notes_and_bad_products_do_not(self):
        for task in ('buffer_prep','enzyme_fractionation_prep','recrystallization_prep'):
            lab,api,answer=self.solve_unsubmitted(task)
            required={k:v for k,v in answer.items() if k in ('batch_id','beaker_id')}
            from tools.evaluation.audit_identification_result_only import submit_native_answer
            self.assertTrue(submit_native_answer(lab,dict(required,measurements=False,reasoning={'bad':True},
                measurement_assessment=answer['measurement_assessment']))['success'])
            self.assertTrue(api.evaluate_episode(lab,lab.submitted_answer)['passed'],task)
            self.assertIsNone(api.evaluate_episode(lab,lab.submitted_answer)['outcome']['evidence_sufficient'])
            if task=='buffer_prep':lab._current()['extra_water_ml']=0.
            elif task=='enzyme_fractionation_prep':lab.batches[lab.product].protein[0]*=.1
            else:lab.batches[required['batch_id']]['residual_solvent_g']=1.
            self.assertFalse(api.evaluate_episode(lab,lab.submitted_answer)['passed'],task)

if __name__=='__main__':unittest.main()
