"""Scientific regression checks for thermal and photoelectric tasks."""
import copy,importlib,json,tempfile,unittest
from pathlib import Path

class ContractCases:
    @classmethod
    def setUpClass(cls):
        cls.module=importlib.import_module('phybench.tasks.'+cls.task_id+'.robot_free')
        cls.tmp=tempfile.TemporaryDirectory();cls.addClassCleanup(cls.tmp.cleanup)
        cls.solved={}
        for level in ('L1','L2','L3'):
            lab=cls.module.create_lab(seed=0,difficulty=level,output_dir=Path(cls.tmp.name))
            cls.module.reference_solve(lab);cls.solved[level]=lab
    def result(self,lab,answer): return self.module.evaluate_episode(lab,answer)
    def test_gate_ablation(self):
        for lab in self.solved.values():
            baseline=lab.submitted_answer
            self.assertTrue(self.result(lab,baseline)['passed'])
            for mode,kind in [('reading','reading'),('evidence','evidence'),('outcome','outcome')]:
                bad=copy.deepcopy(baseline)
                if mode=='reading':
                    for row in bad['measurements']:row['value']+=100
                elif mode=='evidence':bad['measurements']=bad['measurements'][:1]
                else:bad['model_class']='unsupported'
                result=self.result(lab,bad)
                if self.task_id.startswith('thermal'):
                    if mode=='outcome':
                        self.assertFalse(result['outcome']['scientific_result_correct'])
                        self.assertFalse(result['passed'])
                    else:
                        self.assertTrue(result['outcome']['scientific_result_correct'])
                        self.assertTrue(result['passed'])
                        self.assertIsNone(result['outcome']['evidence_sufficient'])
                else:
                    self.assertFalse(result['passed'])
                    self.assertTrue(any(g['kind']==kind and not g['passed'] for g in result['hard_gates']))
        lab=self.module.create_lab(seed=0,output_dir=Path(self.tmp.name))
        if self.task_id.startswith('thermal'):lab.set_power(5)
        else:lab.set_frequency(5e14)
        self.module.reference_solve(lab)
        if self.task_id.startswith('thermal'):self.assertTrue(self.result(lab,lab.submitted_answer)['passed'])
        else:self.assertTrue(any(g['kind']=='order' and not g['passed'] for g in self.result(lab,lab.submitted_answer)['hard_gates']))
    def test_anomaly_cannot_be_omitted_or_replaced_by_unrelated_repeat(self):
        lab=self.solved['L2'];event=next(e for e in lab.events if e['anomaly'])
        bad=copy.deepcopy(lab.submitted_answer)
        bad['measurements']=[r for r in bad['measurements'] if r['reading_id'] not in event['reading_ids']]
        result=self.result(lab,bad)
        if self.task_id.startswith('thermal'):
            self.assertTrue(result['outcome']['scientific_result_correct'])
            self.assertTrue(result['passed'])
            self.assertIsNone(result['outcome']['evidence_sufficient'])
        else:
            self.assertFalse(next(g for g in result['hard_gates'] if g['kind']=='repeat')['passed'])
            self.assertFalse(result['passed'])
    def test_duplicates_and_malformed_records(self):
        lab=self.solved['L1'];bad=copy.deepcopy(lab.submitted_answer)
        bad['measurements']*=3
        if self.task_id.startswith('thermal'):
            self.assertTrue(self.result(lab,bad)['passed'])
        else:
            self.assertFalse(self.result(lab,bad)['passed'])
        bad['measurements']=[None]*100+bad['measurements'][:1]
        if self.task_id.startswith('thermal'):
            self.assertTrue(self.result(lab,bad)['passed'])
        else:
            self.assertFalse(self.result(lab,bad)['passed'])
    def test_forgeries_300_seeds_per_level(self):
        import random
        for level in ('L1','L2','L3'):
            donor=self.solved[level].submitted_answer
            for seed in range(300):
                lab=self.module.create_lab(seed=seed,difficulty=level,output_dir=Path(self.tmp.name))
                for randomize in (False,True):
                    answer=copy.deepcopy(donor)
                    if randomize:
                        rng=random.Random(seed)
                        for r in answer['measurements']:r['value']=rng.random()*100
                    result=self.result(lab,answer)
                    if self.task_id.startswith('thermal'):
                        self.assertIsNone(result['outcome']['evidence_sufficient'])
                        if randomize:
                            self.assertEqual(result['passed'],self.result(lab,donor)['passed'])
                    else:
                        self.assertFalse(result['passed'],(level,seed,randomize))
    def test_read_only_and_no_visual_values(self):
        lab=self.module.create_visual_lab(seed=0,difficulty='L2',output_dir=Path(self.tmp.name))
        lab.state_hypothesis('Test')
        if self.task_id.startswith('thermal'):
            lab.set_power(5);reply=lab.wait_steady(600)
        else:reply=lab.apply_voltage(1.5)
        self.assertEqual(set(reply['observation']),{'event_id','readings'})
        self.assertTrue(all('value' not in r for r in reply['observation']['readings']))
        before=copy.deepcopy(lab.scene_state())
        lab.observe('overview');lab.read_instruments()
        self.assertEqual(before,lab.scene_state())
    def test_invalid_controls_do_not_mutate_and_level_blind(self):
        for bad in (True,float('nan'),float('inf'),-1,1e9):
            lab=self.module.create_lab(seed=0,output_dir=Path(self.tmp.name));before=lab.scene_state()
            result=lab.set_power(bad) if self.task_id.startswith('thermal') else lab.apply_voltage(bad)
            self.assertFalse(result['success']);self.assertEqual(before,lab.scene_state())
        from tests.unit.test_level_blind import _model_inputs,_keys,_strings,LEVEL_KEYS,LEVEL_TEXT
        for level in ('L1','L2','L3'):
            for response in _model_inputs(self.task_id,level,Path(self.tmp.name)):
                self.assertFalse(LEVEL_KEYS & set(_keys(response)))
                for value in _strings(response):self.assertIsNone(LEVEL_TEXT.search(value),value)
    def test_reference_does_not_read_hidden_state(self):
        class PublicOnly:
            def __init__(self,lab):self.lab=lab
            def __getattr__(self,name):
                if name in ('difficulty','truth','_model','events','_displayed','seed'):
                    raise AssertionError('reference accessed hidden '+name)
                return getattr(self.lab,name)
        for level in ('L1','L2','L3'):
            lab=self.module.create_lab(seed=3,difficulty=level,output_dir=Path(self.tmp.name))
            self.module.reference_solve(PublicOnly(lab))
            self.assertTrue(self.result(lab,lab.submitted_answer)['passed'])

    def test_parameter_gates_and_passing_region(self):
        for lab in self.solved.values():
            truth=lab.truth()
            params=({'kappa_1':.05,'kappa_2':.05} if truth['model_class']=='composite' else ({'kappa':.05,'alpha':.002} if truth['model_class']=='temperature_dependent' else {'kappa':.05})) if self.task_id.startswith('thermal') else {'h_over_e':.04,'phi_eV':.08,'space_charge':.04}
            for key,limit in params.items():
                scores=[]
                for ratio in (.1,.5,.99,1.01):
                    answer=copy.deepcopy(lab.submitted_answer)
                    answer[key]=truth[key]+ratio*limit*(1 if key in ('phi_eV','space_charge','alpha') else abs(truth[key]))
                    result=self.result(lab,answer)
                    if ratio<1:
                        self.assertTrue(result['passed'],(key,ratio,result['reason']))
                        scores.append(result['score'] if self.task_id.startswith('thermal') else result['score_components']['parameter_accuracy'])
                    else:
                        if self.task_id.startswith('thermal'):self.assertFalse(result['outcome']['scientific_result_correct'])
                        else:self.assertFalse(next(g for g in result['hard_gates'] if g['id']=='accuracy_'+key)['passed'])
                if self.task_id.startswith('thermal'):self.assertEqual(scores,[1.,1.,1.])
                else:self.assertGreater(scores[0],scores[1]);self.assertGreater(scores[1],scores[2])

    def test_actual_scene_displays_bind_each_record(self):
        from pxr import Usd
        module=importlib.import_module('phybench.tasks.'+self.task_id+'.assets')
        cls=getattr(module, 'ThermalConductivityBench' if self.task_id.startswith('thermal') else 'PhotoelectricEffectBench')
        with tempfile.TemporaryDirectory() as tmp:
            stage=Usd.Stage.CreateInMemory();bench=cls(stage,'/World/Review',texture_dir=tmp).build()
            lab=self.solved['L2'];bench.set_state(lab.scene_state())
            for view in self.module.VISUAL_VIEWS:self.assertEqual(len(bench.camera_view(view)),2)
            if self.task_id.startswith('thermal'):
                temps=[r for r in lab.privileged_reference_readings() if r['instrument']=='temperature_C'][-5:]
                for row in temps:
                    self.assertIn(f"{row['position_mm']:.0f} mm: {row['value']:.1f} C",bench.faces['temperature_values'].signature+bench.faces['temperature_values_2'].signature)
            else:
                value=next(r['value'] for r in reversed(lab.reference_readings()) if r['instrument']=='bias_V')
                self.assertIn(f"Bias = {value:.2f} V",bench.faces['voltmeter'].signature)
            path=Path(tmp)/'scene.usda';stage.Export(str(path));self.assertIsNotNone(Usd.Stage.Open(str(path)))

    def test_prediction_is_prospective_and_required(self):
        lab=self.solved['L1'];predictions=lab.predictions
        lab.predictions=[]
        try:
            if self.task_id.startswith('thermal'):
                result=self.result(lab,lab.submitted_answer)
                self.assertTrue(result['passed'])
                self.assertIsNone(result['outcome']['evidence_sufficient'])
            else:self.assertFalse(self.result(lab,lab.submitted_answer)['passed'])
        finally:lab.predictions=predictions
        p=predictions[0]
        args={k:p[k] for k in ('power_W','temperatures_C')} if self.task_id.startswith('thermal') else {k:v for k,v in p.items() if k!='after_event'}
        if self.task_id.startswith('thermal'):
            with self.assertRaises(ValueError):lab.commit_prediction(**args)
        else:self.assertFalse(lab.commit_prediction(**args)['success'])

    def test_l2_physics_identical_and_l3_needs_revised_model(self):
        first=self.module.create_lab(seed=1,difficulty='L1',output_dir=Path(self.tmp.name))
        second=self.module.create_lab(seed=1,difficulty='L2',output_dir=Path(self.tmp.name))
        if self.task_id.startswith('thermal'):
            self.assertEqual(first._model.temperature_profile(11),second._model.temperature_profile(11))
        else:
            for f in first.public_setup()['available_frequencies_Hz']:
                self.assertEqual(first._model.photocurrent(f,1.2,.25),second._model.photocurrent(f,1.2,.25))
        lab=self.solved['L3'];answer=copy.deepcopy(lab.submitted_answer)
        answer['model_class']='uniform' if self.task_id.startswith('thermal') else 'nominal'
        self.assertFalse(self.result(lab,answer)['passed'])
