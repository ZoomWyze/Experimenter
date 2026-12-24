"""Scientific closed-loop limits and evidence adversaries for amplifier diagnosis."""
import copy,tempfile,unittest,math
from pathlib import Path
from phybench.tasks.opamp_distortion_diagnosis.model import OpampDistortionDiagnosisModel as Model
from phybench.tasks.opamp_distortion_diagnosis.robot_free import create_lab,create_visual_lab,reference_solve
from phybench.tasks.opamp_distortion_diagnosis.evaluator import evaluate_episode

class OpampTests(unittest.TestCase):
    def test_small_signal_transfer_matches_independent_formula(self):
        m=Model(seed=4)
        for f in (1000,20000,50000):
            trace=m.trace(f,.02)
            p=m.parameters
            expected=.02*m.source_gain*p['gain']/math.sqrt(1+(f*p['gain']/p['ft'])**2)
            self.assertAlmostEqual(trace['output_fundamental_v'],expected,delta=.003)

    def test_slew_rail_and_integration_convergence(self):
        m=Model(seed=7)
        large=m.trace(20000,1.2)
        self.assertLessEqual(large['slope_v_per_us'],m.parameters['sr']+.001)
        clipped=m.trace(1000,1.2)
        self.assertLessEqual(clipped['output_max_v'],10)
        self.assertGreaterEqual(clipped['output_min_v'],-10)
        fine=m.trace(20000,1.2,steps_per_cycle=4096)
        self.assertAlmostEqual(large['output_fundamental_v'],fine['output_fundamental_v'],delta=.025)

    def test_level_two_physics_and_image_only(self):
        a=Model(seed=2,difficulty='L1'); b=Model(seed=2,difficulty='L2')
        self.assertEqual(a.parameters,b.parameters)
        with tempfile.TemporaryDirectory() as d:
            lab=create_visual_lab(seed=2,output_dir=Path(d))
            result=lab.acquire_scope()
            self.assertNotIn('waveform',result['observation'])
            self.assertTrue(all('value' not in r for r in result['observation']['readings']))

    def test_original_answer_and_actual_state_without_measurement_gate(self):
        from tests.unit.test_diagnosis_fourth_two_result_only import answer_for,restore
        from tests.unit.current_contract_fixtures import evaluate_fixture
        with tempfile.TemporaryDirectory() as d:
            lab=create_lab(seed=3,difficulty='L4',output_dir=d);a=answer_for(lab);restore(lab)
            self.assertTrue(evaluate_fixture(lab,a)['passed']);self.assertIsNone(evaluate_fixture(lab,a)['outcome']['evidence_sufficient'])
            lab.power_off();self.assertFalse(evaluate_fixture(lab,a)['passed'])

    def test_replay_scope_frequency_tracks_captured_event_not_generator_setting(self):
        from types import SimpleNamespace
        from phybench.tasks.opamp_distortion_diagnosis.assets import OpampDistortionDiagnosisBench
        class Face:
            def set(self,value):self.value=value
        with tempfile.TemporaryDirectory() as d:
            lab=create_lab(seed=3,output_dir=d);lab.set_frequency(1000);lab.acquire_scope();lab.set_frequency(20000)
            bench=SimpleNamespace(faces={k:Face() for k in ('scope','generator','power_meter','circuit_board')})
            OpampDistortionDiagnosisBench.set_state(bench,lab.scene_state())
            self.assertEqual(bench.faces['scope'].value['text'][0],'f 1000 Hz')
            self.assertEqual(bench.faces['generator'].value[0],'20000 Hz')

if __name__=='__main__': unittest.main()
