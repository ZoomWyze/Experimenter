"""Scientific pairs, immutable disturbed displays and direct physical acceptance."""
from tests.unit.current_contract_fixtures import evaluate_fixture
import copy, importlib, tempfile, unittest
import numpy as np
from phybench.tasks import get_task

TASKS=('column_chromatography_prep','enzyme_fractionation_prep')
class ThirdPreparationPairTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
    def lab(self,task,seed=0,level='L4',visual=False):
        m=importlib.import_module('phybench.tasks.'+task+'.robot_free')
        return (m.create_visual_lab if visual else m.create_lab)(seed=seed,difficulty=level,output_dir=self.tmp.name)

    def test_correct_physical_products_accept_wrong_optional_diagnostic_types_and_freeze(self):
        for task in TASKS:
            for notes in (None,False,[],{'unknown':'wrong'},'incorrect'):
                lab=self.lab(task);m=importlib.import_module('phybench.tasks.'+task+'.robot_free')
                from tests.unit.current_contract_fixtures import unsubmitted_reference
                unsubmitted_reference(lab,m)
                self.assertTrue(lab.submit(measurements=notes,reasoning=notes)['success'])
                r=evaluate_fixture(lab,lab.submitted_answer)
                self.assertTrue(r['passed'],r['failed_gates'])
                self.assertEqual(r['score'],1.)
                self.assertIsNone(r['outcome']['evidence_sufficient'])
                frozen=copy.deepcopy(lab.submitted_answer)
                with self.assertRaisesRegex(ValueError,'closed'):lab.submit()
                self.assertEqual(frozen,lab.submitted_answer)

    def test_no_product_cannot_be_saved_by_fabricated_readings_or_notes(self):
        for task in TASKS:
            lab=self.lab(task);lab.submit(measurements=[{'purity':1.,'recovery':1.}],reasoning='perfect product')
            m=importlib.import_module('phybench.tasks.'+task+'.robot_free')
            r=evaluate_fixture(lab,lab.submitted_answer)
            self.assertFalse(r['passed']);self.assertTrue(r['valid'])
            self.assertFalse(evaluate_fixture(lab,None)['valid'])

    def test_pairing_same_actions_preserves_real_scientific_material_state(self):
        for task in TASKS:
            for seed in range(20):
                for ideal,real in (('L1','L2'),('L3','L4')):
                    labs=[self.lab(task,seed,l) for l in (ideal,real)]
                    a,b=labs
                    self.assertEqual(a.public_setup(),b.public_setup())
                    if task.startswith('column'):
                        for lab in labs:
                            lab.spot_sample();lab.develop_plate(0,.5)
                            lab.set_eluent(.5);lab.load_column();lab.advance_column(1.)
                        for s in (.25,.5,.8):
                            for component in ('A','B'):self.assertEqual(a._model.retention(component,s),b._model.retention(component,s))
                        self.assertEqual(a.fractions,b.fractions)
                    else:
                        for lab in labs:
                            lab.set_temperature('feed',12);lab.add_salt('feed',2.)
                            lab.take_sample('feed');lab.assay('sample0');lab.centrifuge('feed')
                        for t in (4,12,20):np.testing.assert_equal(a._model.thresholds(t),b._model.thresholds(t))
                        for key in a.batches:
                            x,y=a.batches[key],b.batches[key]
                            np.testing.assert_equal(x.protein,y.protein)
                            self.assertEqual((x.volume,x.salt),(y.volume,y.salt))

    def test_sparse_anomaly_exposes_variable_position_sign_channel_and_stays_on_original_event(self):
        for task in TASKS:
            for level in ('L2','L4'):
                positions=set();signs=set();channels=set()
                for seed in range(30):
                    lab=self.lab(task,seed,level)
                    if task.startswith('column'):
                        positions.add(lab._model.anomaly_plate);signs.add(np.sign(lab._model.anomaly_delta_mm));channels.add(lab._model.anomaly_component)
                        for _ in range(12):
                            o=lab.spot_sample()['observation'];lab.develop_plate(o['spot_id'],.5)
                        rows=lab.reference_readings();original=copy.deepcopy(rows)
                        lab.read_instruments();self.assertEqual(lab.reference_readings(),original)
                        plates=lab.plates;normal=plates[-1]
                        bad=plates[lab._model.anomaly_plate]
                        self.assertNotEqual((bad['a'],bad['b']),(normal['a'],normal['b']))
                        self.assertEqual(sum((p['a'],p['b'])!=(normal['a'],normal['b']) for p in plates),1)
                    else:
                        positions.add(lab.anomaly_event);signs.add(np.sign(lab.anomaly_delta));channels.add(lab.anomaly_channel)
                        for _ in range(12):
                            s=lab.take_sample('feed')['observation']['sample_id'];lab.assay(s)
                        original=lab.reference_readings();index=lab.anomaly_event
                        lab.assay(lab.assays[index]['sample']);self.assertEqual(lab.reference_readings(),original)
                        bad=[original[int(i)-int(original[0]['reading_id'])]['value'] for i in lab.assays[index]['ids']]
                        normal=[r['value'] for r in original[-3:]]
                        self.assertNotEqual(bad,normal);self.assertTrue(lab.anomaly_used)
                self.assertGreater(len(positions),4);self.assertEqual(signs,{-1.,1.});self.assertEqual(len(channels),2)

    def test_visual_replies_hide_values_but_capture_and_private_display_use_the_same_event(self):
        for task in TASKS:
            numeric=self.lab(task,5);visual=self.lab(task,5,visual=True)
            if task.startswith('column'):
                for lab in (numeric,visual):
                    for _ in range(10):lab.spot_sample();lab.develop_plate(len(lab.spots)-1,.5)
            else:
                for lab in (numeric,visual):
                    for _ in range(10):
                        s=lab.take_sample('feed')['observation']['sample_id'];lab.assay(s)
            def values(lab):return [(r['instrument'],r['value']) for r in lab.reference_readings()]
            self.assertEqual(values(numeric),values(visual))
            for event in visual.transcript:
                if event['type']=='tool_result':
                    for row in event.get('result',{}).get('observation',{}).get('readings',[]):self.assertNotIn('value',row)

    def test_over_budget_retains_scientific_correctness_and_blocks_success(self):
        for task in TASKS:
            lab=self.lab(task);m=importlib.import_module('phybench.tasks.'+task+'.robot_free');m.reference_solve(lab)
            while lab._calls<=200:lab._transcript.append(dict(type='tool_call',name='help',arguments={}))
            r=evaluate_fixture(lab,lab.submitted_answer)
            self.assertTrue(r['outcome']['scientific_result_correct']);self.assertFalse(r['passed'])
            self.assertFalse(r['outcome']['budget_compliant']);self.assertEqual(r['score'],0.)

    def test_declared_levels_schemas_and_setup_are_blind(self):
        from phybench.studio.catalog import get_task_config
        for task in TASKS:
            levels=get_task(task).metadata['difficulties'];self.assertEqual(tuple(levels),('L1','L2','L3','L4'))
            self.assertEqual(len({str(self.lab(task,31,l).public_setup()) for l in levels}),1)
            config=get_task_config(task);submit=next(t for t in config.tools if t['name']=='submit')
            self.assertNotIn('measurements',submit['parameters']['required'])
            self.assertNotIn('reasoning',submit['parameters']['required'])
            self.assertEqual(submit['parameters']['properties']['measurements'],{})
            self.assertEqual(submit['parameters']['properties']['reasoning'],{})

if __name__=='__main__':unittest.main()
