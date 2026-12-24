"""Scientific contract regressions for the confirmed identification pair."""
import copy, importlib, random, tempfile
from pathlib import Path

class IdentificationPairCases:
    @classmethod
    def setUpClass(cls):
        cls.module=importlib.import_module('phybench.tasks.'+cls.task_id+'.robot_free')
        cls.tmp=tempfile.TemporaryDirectory();cls.addClassCleanup(cls.tmp.cleanup);cls.solved={}
        for level in ('L1','L2','L3'):
            lab=cls.module.create_lab(seed=0,difficulty=level,output_dir=Path(cls.tmp.name)/level)
            cls.module.reference_solve(lab);cls.solved[level]=lab
    def result(self,lab,answer):return self.module.evaluate_episode(lab,answer)
    def test_reference_20_seeds_both_tracks_all_levels(self):
        for factory in (self.module.create_lab,self.module.create_visual_lab):
            for level in ('L1','L2','L3'):
                for seed in range(20):
                    lab=factory(seed=seed,difficulty=level,output_dir=Path(self.tmp.name));self.module.reference_solve(lab)
                    r=self.result(lab,lab.submitted_answer);self.assertTrue(r['passed'],(level,seed,r['failed_gates'],r['details']));self.assertLessEqual(lab._calls,200)
    def test_reference_uses_only_public_measurements(self):
        class Public:
            def __init__(self,lab):self._wrapped=lab
            def __getattr__(self,key):
                if key not in {'help','state_hypothesis','measure_standard','load_cuvette','dispense','fill_buffer','add_enzyme','acquire','commit_prediction','submit','submitted_answer','connect_standard','load_cell','set_frequency','set_amplitude','reference_readings'}:raise AssertionError('reference accessed nonpublic state: '+key)
                return getattr(self._wrapped,key)
        for level in ('L1','L2','L3'):
            lab=self.module.create_lab(seed=9,difficulty=level,output_dir=Path(self.tmp.name));self.module.reference_solve(Public(lab));self.assertTrue(self.result(lab,lab.submitted_answer)['passed'])
    def test_parameter_gates_and_continuous_passing_region(self):
        ev=importlib.import_module('phybench.tasks.'+self.task_id+'.evaluator')
        for lab in self.solved.values():
            truth=lab.truth()
            for key,limit in ev.LIMITS.items():
                if key=='tau' and not truth[key]:continue
                scores=[]
                for ratio in (.05,.5,.99,1.01):
                    answer=copy.deepcopy(lab.submitted_answer);answer[key]=truth[key]+ratio*limit*(1 if key in ('beta','rho') else abs(truth[key]));r=self.result(lab,answer)
                    if ratio<1:
                        self.assertTrue(r['passed'],(key,ratio,r['failed_gates']));scores.append(r['score_components']['parameter_accuracy'])
                    else:self.assertFalse(next(g for g in r['hard_gates'] if g['id']=='accuracy_'+key)['passed'])
                self.assertGreater(scores[0],scores[1]);self.assertGreater(scores[1],scores[2])
    def test_missing_anomaly_repeat_prediction_or_calibration_rejected(self):
        lab=self.solved['L2']
        for mode in ('original','repeat','calibration','duplicate','wrong_reading'):
            answer=copy.deepcopy(lab.submitted_answer);event=next(e for e in lab.events if e['anomaly'])
            if mode=='original':remove=event['reading_ids']
            elif mode=='repeat':remove=next(e for e in lab.events if e is not event and e['kind']==event['kind'])['reading_ids']
            elif mode=='calibration':remove=[r for e in lab.events if e['kind']=='standard' for r in e['reading_ids']]
            elif mode=='duplicate':answer['measurements']*=3;remove=[]
            else:
                for r in answer['measurements']:r['value']+=100
                remove=[]
            answer['measurements']=[r for r in answer['measurements'] if r['reading_id'] not in remove];self.assertFalse(self.result(lab,answer)['passed'],mode)
        predictions=lab.predictions;lab.predictions=[]
        try:self.assertFalse(self.result(lab,lab.submitted_answer)['passed'])
        finally:lab.predictions=predictions
        bad=copy.deepcopy(self.solved['L3'].submitted_answer);bad['model_class']='competitive' if self.task_id.startswith('enzyme') else 'semi_infinite';self.assertFalse(self.result(self.solved['L3'],bad)['passed'])
    def test_random_and_textbook_forgeries_300_per_level(self):
        for level in ('L1','L2','L3'):
            for seed in range(300):
                lab=self.module.create_lab(seed=seed,difficulty=level,output_dir=Path(self.tmp.name));textbook=copy.deepcopy(self.solved[level].submitted_answer)
                self.assertFalse(self.result(lab,textbook)['passed']);rng=random.Random(seed)
                for row in textbook['measurements']:row['value']=rng.random()*100
                self.assertFalse(self.result(lab,textbook)['passed'])
    def test_public_invariance_and_readonly_visual_boundary(self):
        labs=[self.module.create_visual_lab(seed=4,difficulty=l,output_dir=Path(self.tmp.name)) for l in ('L1','L2','L3')]
        self.assertEqual(labs[0].public_setup(),labs[1].public_setup());self.assertEqual(labs[0].public_setup(),labs[2].public_setup());self.assertEqual(labs[0].truth(),labs[1].truth());self.assertNotEqual(labs[0].truth(),labs[2].truth())
        lab=labs[1];lab.state_hypothesis('Test a new sample.')
        if self.task_id.startswith('enzyme'):
            lab.load_cuvette();lab.dispense('substrate',50);lab.dispense('inhibitor',120);lab.fill_buffer();lab.add_enzyme();reply=lab.acquire(30)
        else:lab.load_cell();reply=lab.acquire()
        self.assertTrue(reply['success']);self.assertTrue(all('value' not in row for row in reply['observation']['readings']))
        before=lab.scene_state();lab.observe('overview');lab.read_instruments();self.assertEqual(before,lab.scene_state())
        for bad in (True,float('nan'),float('inf'),-1,1e9):
            result=lab.acquire(bad) if self.task_id.startswith('enzyme') else lab.set_frequency(bad)
            self.assertFalse(result['success']);self.assertEqual(before,lab.scene_state())
    def test_prediction_locks_before_new_measurement(self):
        lab=self.module.create_lab(seed=7,output_dir=Path(self.tmp.name));lab.state_hypothesis('Predict before measuring.')
        args=dict(substrate_mM=1.,inhibitor_mM=.5,duration_s=30,absorbance=.1) if self.task_id.startswith('enzyme') else dict(frequency_hz=.07,z_real=300,z_imag=-100)
        self.assertTrue(lab.commit_prediction(**args)['success']);self.assertFalse(lab.commit_prediction(**args)['success']);self.assertEqual(len(lab.predictions),1)
    def test_order_gate(self):
        lab=self.module.create_lab(seed=2,output_dir=Path(self.tmp.name))
        if self.task_id.startswith('enzyme'):lab.load_cuvette()
        else:lab.load_cell()
        self.module.reference_solve(lab);self.assertFalse(next(g for g in self.result(lab,lab.submitted_answer)['hard_gates'] if g['kind']=='order')['passed'])
    def test_scientific_limits_independently(self):
        import numpy as np
        model=importlib.import_module('phybench.tasks.'+self.task_id+'.model')
        if self.task_id.startswith('enzyme'):
            s=.4;i=.7;v=.023;k=.44;ki=.51;beta=.3;p=0.;dt=1e-4
            for _ in range(10000):p+=dt*v*(s-p)/(k*(1+i/ki)/(1+beta*i/ki)+(s-p))
            actual=float(model.product(s,i,60,v,k,ki,beta));self.assertAlmostEqual(p,actual,places=6);self.assertGreater(actual,0);self.assertLess(actual,s)
        else:
            self.assertLess(abs(model.impedance(1e9,20,200,50,100,2)-20),.001)
            self.assertLess(abs(model.impedance(1e-9,20,200,50,100,2)-(20+200+100*np.sqrt(4))),.001)
            zz=model.impedance(np.logspace(-2,4,40),20,200,50,100,2);self.assertTrue(np.all(zz.real>0));self.assertTrue(np.all(zz.imag<=0))
