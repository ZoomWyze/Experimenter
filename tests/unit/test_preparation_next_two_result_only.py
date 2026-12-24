"""Full two-axis pairing and acceptance boundaries for the next two pilots."""
from tests.unit.current_contract_fixtures import evaluate_fixture,replay_call
import copy
import importlib
import json
from pathlib import Path
import tempfile
import unittest

TASKS=('acid_base_liquid_liquid_extraction','batch_distillation_prep')
LEVELS=('L1','L2','L3','L4')


class NextPreparationResultOnlyTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)

    def lab(self,task,level='L1',seed=0,visual=False):
        api=importlib.import_module('phybench.tasks.'+task+'.robot_free')
        return (api.create_visual_lab if visual else api.create_lab)(seed=seed,difficulty=level,output_dir=self.tmp.name)

    def evaluate(self,lab,answer=None):
        api=importlib.import_module('phybench.tasks.'+lab.task_id+'.robot_free')
        return evaluate_fixture(lab,{} if answer is None else answer)

    def prepare_without_assays(self,lab):
        """Privileged acceptance oracle replays only physical preparation actions.

        Values come from a separate development solve, never fabricated reports.
        The accepted target contains no measured records or hypothesis.
        """
        source=self.lab(lab.task_id,lab.difficulty,lab.seed)
        api=importlib.import_module('phybench.tasks.'+lab.task_id+'.robot_free')
        api.reference_solve(source)
        names=({'set_ph','add_solvent','equilibrate','separate'} if lab.task_id==TASKS[0]
               else {'set_cooling','set_power','wait','set_receiver','transfer_fraction','mix_product'})
        for event in source.transcript:
            if event['type']=='tool_call' and event['name'] in names:
                self.assertTrue(getattr(lab,event['name'])(**event['arguments'])['success'])

    def test_correct_physical_product_zero_assays_and_optional_wrong_notes_pass(self):
        for task in TASKS:
            for level in LEVELS:
                for visual in (False,True):
                    with self.subTest(task=task,level=level,visual=visual):
                        lab=self.lab(task,level,visual=visual);self.prepare_without_assays(lab)
                        self.assertFalse(lab._hypotheses)
                        self.assertFalse(lab._displayed if task==TASKS[0] else lab.samples)
                        notes={'measurements':False,'reasoning':{'wrong':'diagnostic'}}
                        if task==TASKS[0]:notes.update(recovery='bad',purity=False,classification='unsupported')
                        else:notes.update(interaction='bad',product_x=[False])
                        self.assertTrue(lab.submit(**notes)['success'])
                        result=self.evaluate(lab,lab.submitted_answer)
                        self.assertTrue(result['passed'],result['reason'])
                        self.assertIsNone(result['outcome']['evidence_sufficient'])
                        self.assertEqual(result['outcome']['evidence_status'],'not_assessed')
                        self.assertEqual(result['score_components'],{})
                        self.assertEqual(result['hard_gates'],[])

    def test_bad_product_cannot_be_rescued_by_claims_or_empty_evidence(self):
        for task in TASKS:
            lab=self.lab(task,'L4')
            self.assertFalse(self.evaluate(lab)['passed'])
            self.prepare_without_assays(lab)
            if task==TASKS[0]:lab._model.product[0]*=.5
            else:lab.product_a*=.7
            self.assertFalse(self.evaluate(lab,{'recovery':1.,'purity':1.,'product_x':.49})['passed'])
            self.assertFalse(self.evaluate(lab,False)['valid'])

    def test_known_law_recipe_can_fail_when_the_science_structure_changes(self):
        for task in TASKS:
            api=importlib.import_module('phybench.tasks.'+task+'.robot_free')
            ideal,unknown=self.lab(task,'L1'),self.lab(task,'L3')
            api.reference_solve(ideal)
            for event in ideal.transcript:
                if event['type']=='tool_call':
                    self.assertTrue(replay_call(unknown,event['name'],event['arguments'])['success'])
            self.assertFalse(self.evaluate(unknown,unknown.submitted_answer)['passed'])

    def test_final_state_branch_boundaries_and_missing_submission(self):
        for task in TASKS:
            lab=self.lab(task,'L4');self.prepare_without_assays(lab)
            api=importlib.import_module('phybench.tasks.'+task+'.robot_free')
            self.assertFalse(evaluate_fixture(lab,None)['valid'])
            if task==TASKS[0]:
                for recovery,purity,expected in ((.92,.92,True),(.92-1e-7,.92,False),(.92,.92-1e-7,False)):
                    altered=copy.deepcopy(lab);altered._model.product=[100*recovery,100*recovery*(1/purity-1)]
                    self.assertEqual(self.evaluate(altered)['passed'],expected)
                for kind in ('active','solvent'):
                    altered=copy.deepcopy(lab)
                    if kind=='active':altered._model.active_volume=.1
                    else:altered._model.solvent_used=30.01
                    self.assertFalse(self.evaluate(altered)['passed'])
            else:
                for sign in (-1,1):
                    for extra,expected in ((0.,True),(1e-7,False)):
                        altered=copy.deepcopy(lab);altered.product_a=altered.product_n*(lab.public_setup()['target_component_a_fraction']+sign*(.012+extra))
                        self.assertEqual(self.evaluate(altered)['passed'],expected)
                for kind in ('unmixed','heating','volume','recovery'):
                    altered=copy.deepcopy(lab)
                    if kind=='unmixed':altered.product_mixed=False
                    if kind=='heating':altered.power=1.
                    if kind=='volume':altered.product_n=.199;altered.product_a=lab.public_setup()['target_component_a_fraction']*.199
                    if kind=='recovery':altered.product_n=.20;altered.product_a=lab.public_setup()['target_component_a_fraction']*.20
                    self.assertFalse(self.evaluate(altered)['passed'],kind)

    def test_budget_science_independence_and_submission_freeze(self):
        for task in TASKS:
            lab=self.lab(task,'L4');self.prepare_without_assays(lab);lab.submit()
            before=copy.deepcopy((lab.truth(),lab.submitted_answer))
            with self.assertRaises(ValueError):lab.submit()
            with self.assertRaises(ValueError):
                lab.set_ph(5.) if task==TASKS[0] else lab.set_power(1.)
            self.assertEqual(before,(lab.truth(),lab.submitted_answer))
            lab._transcript += [dict(type='tool_call',name='help',arguments={})]*201
            result=self.evaluate(lab,lab.submitted_answer)
            self.assertTrue(result['outcome']['scientific_result_correct'])
            self.assertFalse(result['outcome']['budget_compliant']);self.assertFalse(result['passed'])

    def test_same_actions_pair_science_material_and_terminal_truth(self):
        for task in TASKS:
            api=importlib.import_module('phybench.tasks.'+task+'.robot_free')
            for seed in range(10):
                labs=[self.lab(task,l,seed) for l in LEVELS]
                self.assertTrue(all(lab.public_setup()==labs[0].public_setup() for lab in labs))
                for ideal,disturbed in (labs[:2],labs[2:]):
                    api.reference_solve(disturbed)
                    for event in disturbed.transcript:
                        if event['type']=='tool_call':
                            self.assertTrue(replay_call(ideal,event['name'],event['arguments'])['success'])
                    left,right=ideal.truth(),disturbed.truth()
                    left.pop('anomaly_id',None);right.pop('anomaly_id',None)
                    self.assertEqual(left,right)
                    if task==TASKS[0]:
                        self.assertTrue(disturbed._anomaly_used)
                        self.assertEqual(ideal._model.contacts,disturbed._model.contacts)
                    else:
                        self.assertIsNotNone(disturbed._model.anomaly_id)
                        def material_samples(lab):
                            return [{k:v for k,v in sample.items() if k!='aliquot_id'} for sample in lab.samples]
                        self.assertEqual(material_samples(ideal),material_samples(disturbed))
                        self.assertEqual((ideal.still_n,ideal.still_a),(disturbed.still_n,disturbed.still_a))

    def test_four_level_catalog_config_adapters_and_no_hidden_family_in_inputs(self):
        from phybench.studio.catalog import get_task_config,system_instructions_for
        from tools.evaluation.run_numerical_model import numeric_task
        from phybench.tasks import get_task
        for task in TASKS:
            config=get_task_config(task);spec=get_task(task)
            self.assertEqual(spec.metadata['difficulties'],LEVELS)
            self.assertEqual([row['id'] for row in config.public()['difficulties']],list(LEVELS))
            self.assertEqual(config.normalize_difficulty('l4'),'L4')
            lab=self.lab(task,'L4');numeric=numeric_task(task,lab)
            self.assertEqual(numeric.task_prompt,config.task_prompt)
            self.assertIn('Success depends only',system_instructions_for(numeric))
            for adapter in (numeric,config):
                submit=next(t for t in adapter.tools if t['name']=='submit')['parameters']
                self.assertEqual(submit['required'],['decision_summary','observation_review'])
                self.assertEqual(submit['properties']['measurements'],{})
            for hidden in ('second_pka','Margules','L4'):
                self.assertNotIn(hidden,json.dumps([lab.public_setup(),config.task_prompt,config.tools]))
            from tests.unit.current_contract_fixtures import runtime_index
            if task==TASKS[1]:
                # The scientific configuration has its own retained identity;
                # task versions also change for public contracts and grading.
                index=lab._model.config
                source=Path(spec.config_dir)/'result_only_v4_1.json'
                self.assertEqual(index,json.loads(source.read_text(encoding='utf8')))
                self.assertEqual(tuple(index['levels']),LEVELS)
            else:
                index=runtime_index(spec)
                self.assertEqual(index['version'],spec.metadata['version'])
                self.assertEqual(tuple(index['implemented_levels']),LEVELS)
            with self.assertRaises(ValueError):self.lab(task,'L5')
