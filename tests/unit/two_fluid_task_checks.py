"""Reusable checks for the Venturi diagnostic task; no rendered-image acceptance claims."""
import copy
import importlib
import tempfile
from pathlib import Path
import numpy as np


def module(task):
    return importlib.import_module('phybench.tasks.'+task+'.robot_free')


def check_gates(test, task):
    api = module(task)
    with tempfile.TemporaryDirectory() as directory:
        lab = api.create_lab(seed=0,output_dir=Path(directory),difficulty='L3')
        api.reference_solve(lab)
        answer = copy.deepcopy(lab.submitted_answer)
        test.assertTrue(api.evaluate_episode(lab,answer)['passed'])
        altered = copy.deepcopy(answer)
        altered['measurements'][0]['value'] += 100
        altered['measurements'] = altered['measurements'][:1]
        result = api.evaluate_episode(lab,altered)
        test.assertFalse(result['passed'])
        test.assertFalse(result['outcome']['evidence_sufficient'])
        altered = copy.deepcopy(answer)
        altered['measurements'] = []
        test.assertFalse(api.evaluate_episode(lab,altered)['passed'])
        altered = copy.deepcopy(answer)
        altered['a_pa_per_l_min'] = 10000
        test.assertFalse(api.evaluate_episode(lab,altered)['passed'])
        original = lab._transcript
        lab._transcript = [r for r in original if r.get('name')!='state_hypothesis']
        result = api.evaluate_episode(lab,answer)
        test.assertTrue(result['passed'])
        lab._transcript = original


def check_display_mapping(test, task):
    from pxr import Usd
    api = module(task)
    assets = importlib.import_module('phybench.tasks.'+task+'.assets')
    cls = getattr(assets,''.join(p.title() for p in task.split('_'))+'Bench')
    with tempfile.TemporaryDirectory() as directory:
        lab = api.create_lab(seed=0,output_dir=Path(directory),difficulty='L1')
        api.reference_solve(lab)
        stage = Usd.Stage.CreateInMemory()
        bench = cls(stage,'/World/Apparatus').build()
        bench.set_state(lab.scene_state())
        signatures = ' '.join(str(face.signature) for face in bench.faces.values())
        for row in lab.scene_state()['instrument_records']:
            precision = {'working_pa':0,'reference_pa':0,'volume_ml':0,'collection_s':1,'elapsed_s':1}[row['instrument']]
            # Timer may be presented beside the working gauge.
            test.assertIn(f"{row['value']:.{precision}f} {row['unit']}",signatures)
        for view in lab.views:
            eye,target = bench.camera_view(view)
            test.assertEqual(len(eye),3)
            test.assertEqual(len(target),3)


def check_boundaries(test, task):
    api = module(task)
    with tempfile.TemporaryDirectory() as directory:
        lab = api.create_lab(seed=0,output_dir=Path(directory),difficulty='L2')
        lab.state_hypothesis('Independent measurements test the apparatus model.')
        lab.acquire()
        baseline = copy.deepcopy(lab.truth())
        for name,args in [('set_flow',dict(l_min=float('inf'))),('wait',dict(seconds=-1)),('collect',dict(seconds=60)),('zero_meter',dict(correction_pa=100)),('replace_line',{})]:
            test.assertFalse(getattr(lab,name)(**args)['success'])
            test.assertEqual(lab.truth(),baseline)
        # A read or observation reuses the event; neither is independent evidence.
        count = len(lab.reference_readings())
        lab.read_instruments()
        lab.observe(lab.views[0])
        test.assertEqual(len(lab.reference_readings()),count)


def check_original_ablation(test, task):
    api = module(task)
    with tempfile.TemporaryDirectory() as directory:
        lab = api.create_lab(seed=0,output_dir=Path(directory),difficulty='L2')
        api.reference_solve(lab)
        answer = copy.deepcopy(lab.submitted_answer)
        answer['measurements'] = [r for r in answer['measurements'] if r['reading_id']!=lab.anomaly_id]
        result = api.evaluate_episode(lab,answer)
        test.assertFalse(result['passed'])
        test.assertFalse(next(g['passed'] for g in result['outcome']['evidence_checks'] if g['id']=='original_and_independent_repeat'))


def check_guesses(test, task, random):
    api = module(task)
    rng = np.random.default_rng(20261105)
    for level in ('L1','L2','L3'):
        passes = 0
        with tempfile.TemporaryDirectory() as directory:
            for seed in range(300):
                lab = api.create_lab(seed=seed,output_dir=Path(directory),difficulty=level)
                lab.state_hypothesis('A nominal apparatus follows the teaching model.')
                answer = dict(fault=str(rng.choice(['normal','zero_offset','slow_line'])) if random else 'normal',a_pa_per_l_min=float(rng.uniform(80,120)) if random else 100.,b_pa_per_l_min_squared=float(rng.uniform(600,800)) if random else 700.,measurements=[dict(reading_id='0',instrument='reference_pa',value=800.,unit='Pa')],reasoning='Nominal estimate.')
                passes += int(api.evaluate_episode(lab,answer)['passed'])
        test.assertLessEqual(passes,0 if random else 6,(task,level,passes))
