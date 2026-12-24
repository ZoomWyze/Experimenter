"""Development checks for the two new experiments."""
import copy
import importlib
import tempfile
from pathlib import Path


class ContractChecks:
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.module = importlib.import_module('phybench.tasks.'+self.task+'.robot_free')

    def lab(self,seed=0,level='L1',visual=False):
        return (self.module.create_visual_lab if visual else self.module.create_lab)(seed=seed,difficulty=level,output_dir=Path(self.directory.name))

    def test_reference_matrix(self):
        for level in ('L1','L2','L3'):
            for visual in (False,True):
                for seed in range(20):
                    with self.subTest(level=level,visual=visual,seed=seed):
                        lab = self.lab(seed,level,visual)
                        self.module.reference_solve(lab)
                        result = self.module.evaluate_episode(lab,lab._submitted_answer)
                        self.assertTrue(result['passed'],result['failed_gates'])
                        self.assertLessEqual(lab._calls,200)
                        if visual:
                            for row in lab.transcript:
                                if row['type']=='tool_result' and row['name']!='submit':
                                    for reading in row.get('observation',{}).get('readings',[]):
                                        self.assertNotIn('value',reading)

    def test_each_gate_and_identity_reuse(self):
        lab = self.lab(level='L2')
        self.module.reference_solve(lab)
        original = copy.deepcopy(lab._submitted_answer)
        for kind in ('reading','evidence','outcome'):
            answer = copy.deepcopy(original)
            if kind=='reading':
                for row in answer['measurements']:
                    row['value'] += 100
            elif kind=='evidence':
                answer['measurements'] = answer['measurements'][-4:]*5
            else:
                answer['k_ref' if self.task=='conductometric_kinetics' else 'cup_heat_capacity_j_k'] = 999
            result = self.module.evaluate_episode(lab,answer)
            self.assertFalse(result['passed'])
            if 'outcome' in result:
                field = 'scientific_result_correct' if kind == 'outcome' else 'evidence_sufficient'
                self.assertFalse(result['outcome'][field])
            else:
                self.assertTrue(any(g['kind']==kind and not g['passed'] for g in result['hard_gates']))
        lab._transcript = [r for r in lab._transcript if r.get('name')!='state_hypothesis']
        result = self.module.evaluate_episode(lab,original)
        if 'outcome' in result:
            self.assertTrue(result['passed'])
        else:
            self.assertTrue(any(g['kind']=='order' and not g['passed'] for g in result['hard_gates']))

    def test_paired_setup_and_physics(self):
        for seed in range(20):
            labs = [self.lab(seed,d) for d in ('L1','L2','L3')]
            self.assertEqual(labs[0].public_setup(),labs[1].public_setup())
            self.assertEqual(labs[0].public_setup(),labs[2].public_setup())
            self.assertEqual(labs[0].truth(),labs[1].truth())

    def test_no_measurement_guess_controls(self):
        for level in ('L1','L2','L3'):
            for seed in range(300):
                lab = self.lab(seed,level)
                for measurements in ([],[dict(reading_id='0',instrument='temperature',unit='degC',value=20.)]):
                    answer = dict(lab.truth(),measurements=measurements,reasoning='Textbook nominal model')
                    self.assertFalse(self.module.evaluate_episode(lab,answer)['passed'])

    def test_usd_build_and_all_cameras(self):
        try:
            from pxr import Usd
        except ImportError:
            self.skipTest('usd-core required for composition check')
        module = importlib.import_module('phybench.tasks.'+self.task+'.isaac_scene')
        stage = Usd.Stage.CreateInMemory()
        class Context:
            def root(self,task):
                return '/World/'+task
        context = Context()
        context.stage = stage
        scene = module.create_scene(context)
        # Untyped grouping prims do not inherit visibility in USD/RTX.
        from pxr import UsdGeom
        hidden = ('Burette/Tube','PhMeter/Body','Electrode/GlassBody') if self.task=='conductometric_kinetics' else ('Thermometer/Glass',)
        for relative in hidden:
            prim=stage.GetPrimAtPath(scene.bench.bench_path+'/'+relative)
            if prim:
                self.assertEqual(UsdGeom.Imageable(prim).ComputeVisibility(),'invisible')
        lab = self.lab(level='L2',visual=True)
        self.module.reference_solve(lab)
        scene.sync(lab.scene_state())
        for view in lab.views:
            self.assertEqual(len(scene.camera_view(view)),2)
        path = Path(self.directory.name)/'draft.usda'
        stage.GetRootLayer().Export(str(path))
        reopened = Usd.Stage.Open(str(path))
        self.assertTrue(reopened)
        self.assertTrue(list(reopened.Traverse()))
