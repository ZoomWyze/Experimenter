"""Actual product, pair invariants, persistent acquisition faults and budget."""
from tests.unit.current_contract_fixtures import evaluate_fixture
import copy
import importlib
import tempfile
import unittest
import numpy as np
from phybench.tasks import get_task

TASKS=('isopentyl_acetate_prep','recrystallization_prep')

class FourthPreparationPairTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
    def lab(self,task,seed=0,level='L4',visual=False):
        m=importlib.import_module('phybench.tasks.'+task+'.robot_free')
        return (m.create_visual_lab if visual else m.create_lab)(seed=seed,difficulty=level,output_dir=self.tmp.name)

    def solved(self,task):
        lab=self.lab(task);m=importlib.import_module('phybench.tasks.'+task+'.robot_free')
        from tests.unit.current_contract_fixtures import unsubmitted_reference
        captured=unsubmitted_reference(lab,m)
        return lab,m,captured

    def test_no_evidence_wrong_optional_types_and_first_submission_freeze(self):
        for task in TASKS:
            for notes in (None,False,[],{'wrong':'data'},123):
                lab,m,args=self.solved(task)
                required={'batch_id':args['batch_id']} if task.startswith('recrystall') else {}
                self.assertTrue(lab.submit(**required,measurements=notes,reasoning=notes)['success'])
                r=evaluate_fixture(lab,lab.submitted_answer)
                self.assertTrue(r['passed'],r['failed_gates']);self.assertEqual(r['score'],1.)
                self.assertIsNone(r['outcome']['evidence_sufficient'])
                frozen=copy.deepcopy(lab.submitted_answer)
                with self.assertRaisesRegex(ValueError,'closed'):lab.help()
                self.assertEqual(frozen,lab.submitted_answer)

    def test_bad_product_is_not_rescued_by_report_and_invalid_identity_does_not_freeze(self):
        for task in TASKS:
            lab=self.lab(task);m=importlib.import_module('phybench.tasks.'+task+'.robot_free')
            if task.startswith('recrystall'):
                for bad in (True,-1,'0',None,100):self.assertFalse(lab.submit(bad)['success'])
                self.assertIsNone(lab.submitted_answer)
                bid=lab.load_batch(.1,'methanol')['observation']['batch_id'];lab.submit(bid,measurements=[{'purity':1.}])
            else:lab.submit(measurements=[{'purity':1.}])
            r=evaluate_fixture(lab,lab.submitted_answer)
            self.assertTrue(r['valid']);self.assertFalse(r['passed'])
            self.assertFalse(evaluate_fixture(lab,None)['valid'])

    def test_scientific_material_pairs_share_same_actions(self):
        for task in TASKS:
            for seed in range(15):
                for a,b in (('L1','L2'),('L3','L4')):
                    labs=[self.lab(task,seed,k) for k in (a,b)]
                    for lab in labs:
                        if task.startswith('isopentyl'):
                            lab.add_acid('feed',.1);lab.react('feed',40);lab.take_sample('feed');lab.assay('sample0')
                        else:
                            p=lab.prepare_probe('methanol')['observation']['probe_id'];lab.set_probe_temperature(p,40)
                            s=lab.take_saturated_sample(p)['observation']['residue_id'];lab.evaporate_sample(s);lab.weigh_sample(s)
                            lab.load_batch(.1,'methanol');lab.add_solvent(0,1.)
                    x,y=labs
                    self.assertEqual(x.public_setup(),y.public_setup())
                    if task.startswith('isopentyl'):
                        np.testing.assert_equal(x.batches['feed'].moles,y.batches['feed'].moles)
                        self.assertEqual(x.truth(),y.truth())
                    else:
                        self.assertEqual(x.batches,y.batches);self.assertEqual(x.truth(),y.truth())
                        self.assertEqual(vars(x._model),vars(y._model))

    def test_anomalies_have_variable_source_position_sign_and_replay_is_fixed(self):
        for task in TASKS:
            for level in ('L2','L4'):
                sources=set();positions=set();signs=set()
                for seed in range(40):
                    lab=self.lab(task,seed,level)
                    if task.startswith('isopentyl'):
                        sources.add(lab.anomaly_channel);positions.add(lab.anomaly_event);signs.add(np.sign(lab.anomaly_delta))
                        for _ in range(8):
                            sid=lab.take_sample('feed')['observation']['sample_id'];lab.assay(sid)
                        original=copy.deepcopy(lab.reference_readings());lab.assay(lab.assays[lab.anomaly_event]['sample'])
                        self.assertEqual(original,lab.reference_readings());self.assertTrue(lab.anomaly_used)
                        values=[[r['value'] for r in original[i*4:i*4+4]] for i in range(8)]
                        self.assertEqual(sum(v!=values[-1] for v in values),1)
                    else:
                        fault=lab._fault;sources.add(fault.source);positions.add(fault.position);signs.add(fault.sign)
                        # Exercise whichever real instrument was selected, with real
                        # material for the purity branch and independent specimens.
                        if fault.source=='purity':
                            m=importlib.import_module('phybench.tasks.'+task+'.robot_free')
                            # Build a good product in this seed's lab without submitting.
                            from tests.unit.current_contract_fixtures import unsubmitted_reference
                            unsubmitted_reference(lab,m)
                            self.assertTrue(any(row[-1] for row in fault.records))
                            s=next(s for s in lab.samples if ('purity',s['id']) in fault.cache and fault.cache['purity',s['id']][1])
                            old=lab._fault.cache['purity',s['id']][0];lab.assay_purity(s['id'])
                            self.assertEqual(old,lab._fault.cache['purity',s['id']][0])
                        else:
                            p=lab.prepare_probe('methanol')['observation']['probe_id']
                            for _ in range(8):
                                lab.set_probe_temperature(p,40)
                                s=lab.take_saturated_sample(p)['observation']['residue_id'];lab.evaporate_sample(s);lab.weigh_sample(s)
                            bad=[r for r in fault.records if r[-1]];self.assertEqual(len(bad),1)
                            if fault.source=='residue':
                                lab.weigh_sample(bad[0][2]);self.assertEqual(lab.reference_readings()[-1]['value'],round(bad[0][4],4))
                            self.assertFalse(fault.records[-1][-1]) if fault.source=='temperature' else None
                self.assertEqual(len(positions),4);self.assertEqual(signs,{-1.,1.})
                self.assertEqual(len(sources),2 if task.startswith('isopentyl') else 3)

    def test_visual_numeric_display_events_match_without_value_transport(self):
        for task in TASKS:
            labs=[self.lab(task,7,visual=v) for v in (False,True)]
            for lab in labs:
                if task.startswith('isopentyl'):
                    for _ in range(6):lab.take_sample('feed');lab.assay('sample'+str(len(lab.samples)-1))
                else:
                    lab.prepare_probe('methanol')
                    for _ in range(6):
                        lab.set_probe_temperature(0,40);lab.take_saturated_sample(0)
                        lab.evaporate_sample(len(lab.residues)-1);lab.weigh_sample(len(lab.residues)-1)
            self.assertEqual([(r['instrument'],r['value']) for r in labs[0].reference_readings()],
                             [(r['instrument'],r['value']) for r in labs[1].reference_readings()])
            for event in labs[1].transcript:
                if event['type']=='tool_result':
                    for row in event.get('result',{}).get('observation',{}).get('readings',[]):self.assertNotIn('value',row)

    def test_over_budget_retains_science_and_blocks_complete_success(self):
        for task in TASKS:
            lab,m,args=self.solved(task)
            lab.submit(**({'batch_id':args['batch_id']} if task.startswith('recrystall') else {}))
            while lab._calls<=200:lab._transcript.append(dict(type='tool_call',name='help',arguments={}))
            r=evaluate_fixture(lab,lab.submitted_answer)
            self.assertTrue(r['outcome']['scientific_result_correct']);self.assertFalse(r['passed'])
            self.assertFalse(r['outcome']['budget_compliant']);self.assertEqual(r['score'],0.)

    def test_four_levels_and_optional_diagnostics_schema(self):
        from phybench.studio.catalog import get_task_config
        for task in TASKS:
            levels=get_task(task).metadata['difficulties'];self.assertEqual(tuple(levels),('L1','L2','L3','L4'))
            self.assertEqual(len({str(self.lab(task,31,k).public_setup()) for k in levels}),1)
            config=get_task_config(task);submit=next(t for t in config.tools if t['name']=='submit')
            for key in ('measurements','reasoning'):
                self.assertNotIn(key,submit['parameters']['required']);self.assertEqual(submit['parameters']['properties'][key],{})
