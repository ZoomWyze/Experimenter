"""Physical counterexamples for the preparation mechanism and interface review."""
import copy
import importlib
import pickle
import tempfile
import unittest
from unittest.mock import patch
import numpy as np
from phybench.tasks import BUILTIN_TASKS

TASKS=tuple(t.id for t in BUILTIN_TASKS.values() if t.metadata.get('task_type')=='preparation')
CONTROLS={
    'acid_base_liquid_liquid_extraction':('set_ph',{'ph':5.}),
    'batch_distillation_prep':('set_power',{'power_w':100.}),
    'buffer_prep':('add_titrant',{'volume_ml':.1}),
    'column_chromatography_prep':('set_eluent',{'strength':.5}),
    'enzyme_fractionation_prep':('add_salt',{'batch_id':'feed','mass_g':.1}),
    'isopentyl_acetate_prep':('aliquot',{'mass_g':.5}),
    'protein_working_solution_prep':('dispense_stock',{'volume_ul':100.}),
    'recrystallization_prep':('load_batch',{'feed_mass_g':.1,'solvent':'methanol'}),
    'spectral_mixture_prep':('transfer_stock',{'source':'stock_a','volume_ml':1.}),
    'solid_state_spinel_preparation':('calcine',{'batch_id':0,'temperature_c':1200.,'hours':.5})}

def physical(lab):
    # Operational logs/call counters may advance on rejection; matter, displays
    # and scientific state may not. Public fields contain the physical ledgers.
    state={k:v for k,v in vars(lab).items() if not k.startswith('_')}
    for k in ('_beakers','_model','_displayed','_latest','_fault'):
        if hasattr(lab,k):state[k]=getattr(lab,k)
    return pickle.dumps(state,protocol=4)

class PreparationDeepReviewTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
    def lab(self,task,level='L1',seed=3,visual=False):
        api=importlib.import_module('phybench.tasks.'+task+'.robot_free')
        return (api.create_visual_lab if visual else api.create_lab)(seed=seed,difficulty=level,output_dir=self.tmp.name)
    def collect(self,lab):
        for name,args in (('load_batch',(.2,'methanol')),('add_solvent',(0,1.)),
                          ('heat_batch',(0,60.)),('hot_filter',(0,)),
                          ('cool_batch',(0,20.)),('collect_crystals',(0,))):
            self.assertTrue(getattr(lab,name)(*args)['success'],name)
    def ledger(self,lab):
        for b in lab.batches:
            samples=[s for s in lab.samples if s['batch_id']==b['id']]
            self.assertAlmostEqual(b['target']+b['waste_target']+sum(s['target'] for s in samples),b['feed_mass']*lab._model.target_fraction,places=12)
            self.assertAlmostEqual(b['impurity']+b['waste_impurity']+sum(s['impurity'] for s in samples),b['feed_mass']*(1-lab._model.target_fraction),places=12)
            self.assertAlmostEqual(sum(b[k] for k in ('liquid_solvent_g','residual_solvent_g','waste_solvent_g','evaporated_solvent_g'))+sum(s['solvent_g'] for s in samples),b['solvent_added_g'],places=12)

    def test_invalid_controls_never_change_material_or_display_all_ten_four_levels(self):
        self.assertEqual(len(TASKS),10)
        for task in TASKS:
            for level in next(t for t in BUILTIN_TASKS.values() if t.id==task).metadata['difficulties']:
                lab=self.lab(task,level)
                if task=='buffer_prep':lab.prepare_beaker()
                if task=='solid_state_spinel_preparation':lab.mix_batch(1.,1.)
                name,args=CONTROLS[task];key=next(k for k,v in args.items() if isinstance(v,float))
                for bad in (True,'0.5',float('nan'),float('inf'),-1e20):
                    with self.subTest(task=task,level=level,bad=repr(bad)):
                        before=physical(lab)
                        self.assertFalse(getattr(lab,name)(**dict(args,**{key:bad}))['success'])
                        self.assertEqual(before,physical(lab))

    def test_first_submission_freezes_material_and_readings_all_ten_four_levels(self):
        for task in TASKS:
            api=importlib.import_module('phybench.tasks.'+task+'.robot_free')
            for level in next(t for t in BUILTIN_TASKS.values() if t.id==task).metadata['difficulties']:
                with self.subTest(task=task,level=level):
                    lab=self.lab(task,level);api.reference_solve(lab)
                    self.assertTrue(api.evaluate_episode(lab,lab.submitted_answer)['passed'])
                    before=physical(lab);answer=copy.deepcopy(lab.submitted_answer)
                    name,args=CONTROLS[task]
                    with self.assertRaises(ValueError):getattr(lab,name)(**args)
                    self.assertEqual(before,physical(lab));self.assertEqual(answer,lab.submitted_answer)

    def test_buffer_charge_balance_and_capacity_are_independently_consistent(self):
        for level in ('L1','L3'):
            lab=self.lab('buffer_prep',level);m=lab._model
            for dose,water in ((0.,0.),(7.5,0.),(12.,75.),(20.,100.)):
                ph=m.ph(dose,water);h=10**-ph;v=(50+dose+water)/1000
                negative=sum(n/v/(1+h/10**-p) for n,p in zip(m.acid_moles,m.pkas))+1e-14/h
                self.assertAlmostEqual(negative,h+.1*dose/1000/v,places=12)
                delta=1e-7
                derivative=1000*2*delta/(m.challenge_ph(dose,water,delta)-m.challenge_ph(dose,water,-delta))
                self.assertAlmostEqual(derivative/m.capacity(dose,water),1.,delta=1e-6)
                self.assertAlmostEqual(m.challenge_ph(dose,water,0.),ph,places=10)

    def test_capacity_instrument_uses_quantized_endpoints_not_truth_derivative(self):
        lab=self.lab('buffer_prep');lab.prepare_beaker();lab.add_titrant(12.)
        with patch.object(lab._model,'capacity',side_effect=AssertionError('truth oracle')):
            response=lab.measure_capacity()['observation']
        self.assertEqual(response['capacity_mmol_l_ph'],round(.4/(response['ph_plus']-response['ph_minus']),2))
        self.assertEqual(response['capacity_mmol_l_ph'],lab.read_instruments()['observation']['capacity_mmol_l_ph'])
        lab.add_water(.1);self.assertIsNone(lab._current()['capacity_event'])

    def test_enzyme_activity_uses_rate_and_measured_mass_with_fixed_assay_conditions(self):
        lab=self.lab('enzyme_fractionation_prep');lab.add_salt('feed',.1)
        first=lab.take_sample('feed')['observation']['sample_id'];lab.set_temperature('feed',20.)
        second=lab.take_sample('feed')['observation']['sample_id']
        for sid in (first,second):lab.assay_native_activity(sid)
        a,b=(lab.samples[s]['native_channels'] for s in (first,second))
        self.assertEqual(a,b)
        raw={k:v for k,v,u in a}
        self.assertEqual(raw['native_activity'],round(raw['native_rate']/((raw['native_E_abs']-.02)/.3),2))
        lab.batches['feed'].salt=0.;lab.assay_native_activity(first)
        self.assertEqual(a,lab.samples[first]['native_channels'])
        ids={r['instrument'] for r in lab.read_instruments()['observation']['current']}
        self.assertTrue({'native_rate','native_E_abs','native_activity'}<=ids)

    def test_empty_enzyme_sample_cannot_report_specific_activity(self):
        lab=self.lab('enzyme_fractionation_prep');lab.batches['feed'].protein[:]=0.
        sid=lab.take_sample('feed')['observation']['sample_id']
        r=lab.assay_native_activity(sid)['observation']
        self.assertFalse(r['normalization_available'])
        self.assertNotIn('native_activity',{r['instrument'] for r in r['readings']})

    def test_enzyme_numeric_reopen_and_shared_face_select_the_same_event_page(self):
        from phybench.tasks.enzyme_fractionation_prep.display import product_reading_ids
        lab=self.lab('enzyme_fractionation_prep');lab.designate_product('feed');lab.measure_product()
        sid=lab.take_sample('feed')['observation']['sample_id'];lab.assay_native_activity(sid)
        for page in ('native','volume'):
            if page=='volume':lab.measure_product()
            shown=set(product_reading_ids(lab.scene_state()))
            reopened={r['reading_id'] for r in lab.read_instruments()['observation']['current']}
            self.assertEqual(shown,reopened)
            instruments={r['instrument'] for r in lab.read_instruments()['observation']['current']}
            self.assertEqual('native_activity' in instruments,page=='native')

    def test_centrifugation_and_dialysis_conserve_each_protein_and_salt(self):
        lab=self.lab('enzyme_fractionation_prep');lab.add_salt('feed',2.)
        initial=lab.batches['feed'];protein=initial.protein.copy();salt=initial.salt
        r=lab.centrifuge('feed')['observation'];self.assertNotIn('feed',lab.batches)
        np.testing.assert_allclose(sum((b.protein for b in lab.batches.values())),protein,rtol=0,atol=1e-12)
        key=r['pellet_id'];before=physical(lab)
        self.assertFalse(lab.centrifuge('feed')['success']);self.assertEqual(before,physical(lab))
        lab.add_buffer(key,2.);lab.load_dialysis(key);lab.replace_bath(100.)
        for _ in range(2):
            lab.wait_dialysis(3.)
            self.assertAlmostEqual(sum(b.salt for b in lab.batches.values())+lab.dialysis['bath_salt']+lab.discarded_salt,salt,places=12)
            lab.replace_bath(100.)
        lab.recover_dialysis()
        self.assertAlmostEqual(sum(b.salt for b in lab.batches.values())+lab.discarded_salt,salt,places=12)

    def test_wet_failing_crystals_can_be_sampled_and_diagnosed(self):
        lab=self.lab('recrystallization_prep');self.collect(lab);self.ledger(lab)
        sid=lab.take_product_sample(0)['observation']['sample_id'];s=lab.samples[sid]
        self.assertAlmostEqual(s['target']+s['impurity']+s['solvent_g'],.005,places=14)
        lab.assay_residual_solvent(sid);value=lab.reference_readings()[-1]['value']
        self.assertGreater(value,.002);self.ledger(lab)
        lab.dry_crystals(0,60.);lab.assay_residual_solvent(sid)
        self.assertEqual(value,lab.reference_readings()[-1]['value']);self.ledger(lab)
        new=lab.take_product_sample(0)['observation']['sample_id'];lab.assay_residual_solvent(new)
        self.assertLess(lab.reference_readings()[-1]['value'],.002);self.ledger(lab)

    def test_washing_and_drying_have_explicit_solvent_sinks_and_semigroup(self):
        a,b=self.lab('recrystallization_prep'),self.lab('recrystallization_prep')
        for lab in (a,b):self.collect(lab)
        a.wash_crystals(0,.1);a.wash_crystals(0,.2);b.wash_crystals(0,.3)
        for key in ('target','impurity','residual_solvent_g','waste_solvent_g'):
            self.assertAlmostEqual(a.batches[0][key],b.batches[0][key],places=12)
        a.dry_crystals(0,3.);a.dry_crystals(0,7.);b.dry_crystals(0,10.)
        for key in ('target','impurity','residual_solvent_g','evaporated_solvent_g'):
            self.assertAlmostEqual(a.batches[0][key],b.batches[0][key],places=12)
        for lab in (a,b):
            self.ledger(lab);before=physical(lab)
            self.assertFalse(lab.collect_crystals(0)['success']);self.assertEqual(before,physical(lab))

    def test_recrystal_phase_never_certifies_quality_and_empty_cake_cannot_crash(self):
        lab=self.lab('recrystallization_prep');self.collect(lab)
        lab.dry_crystals(0,1.);self.assertEqual(lab.batches[0]['phase'],'drying')
        lab.dry_crystals(0,60.);self.assertEqual(lab.batches[0]['phase'],'drying')
        # A fully dissolved/no-solid mother liquor produces an empty cake.
        other=self.lab('recrystallization_prep');other.load_batch(.05,'methanol')
        other.add_solvent(0,10.);other.heat_batch(0,60.);other.hot_filter(0);other.cool_batch(0,20.);other.collect_crystals(0)
        other.batches[0]['impurity']=0.;other.batches[0]['residual_solvent_g']=0.
        self.assertTrue(other.dry_crystals(0,1.)['success'])
        self.assertFalse(other.take_product_sample(0)['success'])

    def test_headspace_is_separate_from_consumed_chromatography_and_melting_portions(self):
        lab=self.lab('recrystallization_prep');self.collect(lab)
        sid=lab.take_product_sample(0)['observation']['sample_id']
        lab.assay_purity(sid);lab.measure_melting_range(sid);lab.assay_residual_solvent(sid)
        rows=lab.reference_readings()[-2:]
        self.assertEqual(rows[-1]['value'],round(rows[0]['value']/1e5,5));self.ledger(lab)

    def test_wet_sampling_removes_trapped_impurity_inventory_before_further_washing(self):
        lab=self.lab('recrystallization_prep');self.collect(lab)
        b=lab.batches[0];before=b['captured_impurity'];total=b['target']+b['impurity']+b['residual_solvent_g']
        lab.take_product_sample(0)
        self.assertAlmostEqual(b['captured_impurity'],before*(1-.005/total),places=14)
        lab.wash_crystals(0,.1);self.ledger(lab)

    def test_overrange_spectral_signal_saturates_in_both_tracks_without_truth_precision(self):
        for visual in (False,True):
            lab=self.lab('spectral_mixture_prep',visual=visual)
            sid=lab.take_aliquot('stock_a',9.)['observation']['sample_id'];lab.mix_sample(sid)
            r=lab.measure_absorbance(sid,450)['observation'];row=lab.reference_readings()[-1]
            self.assertFalse(r['within_range']);self.assertEqual(row['value'],1.5);self.assertEqual(row['range_status'],'HIGH')
            if visual:self.assertNotIn('value',r['readings'][0])
            lab.measure_absorbance(sid,450);self.assertEqual(row['value'],lab.reference_readings()[-1]['value'])

    def test_underfilled_spectral_product_can_be_homogenized_and_diagnosed_but_fails_volume(self):
        lab=self.lab('spectral_mixture_prep');lab.transfer_stock('stock_a',10.)
        self.assertTrue(lab.mix_batch()['success'])
        sid=lab.take_aliquot('product',.5)['observation']['sample_id']
        lab.fill_sample(sid);lab.mix_sample(sid)
        self.assertTrue(lab.measure_absorbance(sid,450)['success'])
        api=importlib.import_module('phybench.tasks.spectral_mixture_prep.robot_free')
        self.assertIn('homogeneous_batch',api.evaluate_episode(lab,{'batch_revision':lab.revision})['failed_gates'])
        lab.fill_batch();self.assertFalse(lab.batch_mixed)

    def test_column_inventory_never_negative_at_floating_boundary_and_mix_has_display_precision(self):
        lab=self.lab('column_chromatography_prep');lab.set_eluent(.5);lab.load_column()
        lab.fractions.append(dict(id=0,a=.123456789,b=.234567891,assays=[]))
        mass=sum(lab.fractions[0][k] for k in ('a','b'))
        self.assertTrue(lab.transfer_fraction(0,mass+5e-10)['success'])
        self.assertGreaterEqual(lab.fractions[0]['a'],0.);self.assertGreaterEqual(lab.fractions[0]['b'],0.)
        self.assertAlmostEqual(lab.product_a+lab.product_b,mass,places=14)
        lab.mix_product();self.assertEqual(lab.reference_readings()[-1]['value'],round(mass,2))

if __name__=='__main__':unittest.main()
