"""Conserved extraction, fixed display events and valid alternate strategies."""
import copy
import tempfile
import unittest
from phybench.tasks.acid_base_liquid_liquid_extraction import robot_free as api

class ExtractionTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
    def lab(self,level='L1',seed=7,visual=False):
        return (api.create_visual_lab if visual else api.create_lab)(seed=seed,difficulty=level,output_dir=self.tmp.name)
    def contact(self,lab,ph=5.2,volume=5.):
        for result in (lab.set_ph(ph),lab.add_solvent(volume),lab.equilibrate(10)):
            self.assertTrue(result['success'])
    def test_mass_solvent_and_idempotent_equilibrium(self):
        for level in ('L1','L4'):
            lab=self.lab(level);self.contact(lab)
            before=copy.deepcopy(lab.truth())
            for _ in range(10):lab.equilibrate(10)
            self.assertEqual(before,lab.truth());self.assertEqual(len(lab._model.contacts),1)
            lab.separate('product');product=list(lab._model.product)
            lab.set_ph(8);self.assertEqual(product,lab._model.product)
            lab.add_solvent(25);lab.equilibrate(10);lab.separate('waste')
            lab._model.assert_conserved();self.assertEqual(lab._model.solvent_used,30.)
            self.assertFalse(lab.add_solvent(.5)['success'])
    def test_invalid_controls_are_transactional(self):
        lab=self.lab();before=copy.deepcopy(lab._model.__dict__)
        for value in (True,'5',float('nan'),float('inf'),-1,99):
            self.assertFalse(lab.set_ph(value)['success']);self.assertFalse(lab.add_solvent(value)['success'])
        self.assertEqual(before,lab._model.__dict__)
        self.contact(lab);before=copy.deepcopy(lab._model.__dict__)
        for result in (lab.set_ph(6),lab.add_solvent(1),lab.separate('unknown'),lab.equilibrate(float('nan'))):
            self.assertFalse(result['success'])
        self.assertEqual(before,lab._model.__dict__)
    def test_all_fault_variants_fixed_events_and_new_assays_recover(self):
        for level in ('L2','L4'):
            seen=set()
            for seed in range(150):
                lab=self.lab(level,seed);m=lab._model
                key=m.anomaly_contact,m.anomaly_phase,m.anomaly_scale,m.anomaly_position
                if key in seen:continue
                seen.add(key)
                for cid in (1,2):
                    self.contact(lab,5.,1.)
                    for phase in ('organic','aqueous'):
                        values=[]
                        for _ in range(3):
                            row=lab.assay_phase(phase)['observation'];values.append(row['a_mg'])
                            self.assertEqual(lab.read_assay()['observation']['readings'][-1],row)
                        if cid==m.anomaly_contact and phase==m.anomaly_phase:
                            self.assertEqual(len(set(values)),2)
                            self.assertEqual(sum(v==sorted(values)[1] for v in values),2)
                    lab.separate('product')
                self.assertEqual(sum(r['anomaly'] for r in lab._displayed),1)
            self.assertEqual(len(seen),16)
    def test_visual_and_numeric_same_events_no_hidden_error_flag(self):
        for level in ('L1','L2','L3','L4'):
            numeric,visual=self.lab(level),self.lab(level,visual=True)
            for lab in (numeric,visual):self.contact(lab,5.,1.)
            for phase in ('organic','aqueous','organic','aqueous'):
                n=numeric.assay_phase(phase)['observation'];v=visual.assay_phase(phase)['observation']
                shown=visual.scene_state()['readings'][-1]
                self.assertEqual(set(v),{'reading_id','contact_id','phase','display_quantities'})
                self.assertEqual(v['display_quantities'],
                                 {'A':'a_mg','B':'b_mg','V':'volume_ml','pH':'ph'})
                self.assertEqual({k:v for k,v in n.items() if k!='reading_id'}, {k:v for k,v in shown.items() if k!='reading_id'})
                self.assertNotIn('anomaly',n)
    def test_alternate_contact_count_is_feasible_display_based_strategy(self):
        for level in ('L1','L2','L3','L4'):
            for seed in (31,87,191):
                lab=self.lab(level,seed);api.reference_solve(lab,production_contacts=9)
                self.assertTrue(api.evaluate_episode(lab,lab.submitted_answer)['passed'])
