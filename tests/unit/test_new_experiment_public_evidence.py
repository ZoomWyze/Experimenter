"""Current amplifier public result contract reaches both tracks in every registered level."""
import json,tempfile,unittest
from phybench.tasks import get_task
from phybench.studio.catalog import get_task_config
from tools.evaluation.run_numerical_model import numeric_task
from phybench.tasks.opamp_distortion_diagnosis import robot_free as api
class PublicEvidenceTests(unittest.TestCase):
    def test_uniform_result_contract_and_optional_notes(self):
        setups=[]
        for level in get_task('opamp_distortion_diagnosis').metadata['difficulties']:
            with tempfile.TemporaryDirectory() as d:
                lab=api.create_lab(seed=8,output_dir=d,difficulty=level);setups.append(lab.public_setup())
                for cfg in (get_task_config(lab.task_id),numeric_task(lab.task_id,lab)):
                    submit=next(t for t in cfg.tools if t['name']=='submit')
                    self.assertNotIn('measurements',submit['parameters']['required']);self.assertNotIn('reasoning',submit['parameters']['required'])
                    self.assertNotIn('commit_diagnosis',[t['name'] for t in cfg.tools])
        self.assertTrue(all(s==setups[0] for s in setups))
    def test_no_reserved_frequency_or_group_coverage_gate(self):
        from tests.unit.test_diagnosis_fourth_two_result_only import answer_for,restore
        for factory in (api.create_lab,api.create_visual_lab):
            with tempfile.TemporaryDirectory() as d:
                lab=factory(seed=3,output_dir=d,difficulty='L4');a=answer_for(lab)
                for f in (700,1700):lab.set_frequency(f);self.assertTrue(lab.acquire_scope()['success'])
                restore(lab);a['measurements']={'missing':'entire groups'}
                self.assertTrue(api.evaluate_episode(lab,a)['passed'])
