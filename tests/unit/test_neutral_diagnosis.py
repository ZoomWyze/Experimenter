"""Alternative diagnosis labels must not name a hidden response mechanism."""
import copy
import importlib
import json
import tempfile
import unittest
from phybench.core.public_diagnosis import ALTERNATIVES
from phybench.robot_free.plugins import get_robot_free_plugin
from phybench.robot_free.isolation import dispatch,public_tools
from phybench.studio.catalog import get_task_config


class NeutralDiagnosisTests(unittest.TestCase):
    def test_unknown_task_has_no_alternative_projection(self):
        from phybench.core.public_diagnosis import label
        for task in (None, 'unknown_task'):
            self.assertIsNone(ALTERNATIVES.get(task))
            self.assertEqual(label(task, 'other'), 'other')

    def test_source_schema_and_both_tracks_do_not_name_alternative_mechanisms(self):
        with tempfile.TemporaryDirectory() as folder:
            for task,(field,names) in ALTERNATIVES.items():
                raw=importlib.import_module(f'phybench.tasks.{task}.contract')
                constants={k:v for k,v in vars(raw).items() if k.isupper() and isinstance(v,(str,dict))}
                cfg=get_task_config(task)
                enum=next(t for t in cfg.tools if t['name']=='submit')['parameters']['properties'][field]['enum']
                self.assertIn('other',enum);self.assertEqual(len(enum),len(set(enum)))
                for level in ('L1','L2','L3','L4'):
                    for visual in (False,True):
                        p=get_robot_free_plugin(task)
                        lab=(p.create_visual_lab if visual else p.create_lab)(seed=7,difficulty=level,output_dir=folder)
                        public=[cfg.task_prompt,cfg.tools,constants,dispatch(public_tools(lab),dict(name='help',args=[],kwargs={}))]
                        text=json.dumps(public)
                        for name in names:self.assertNotIn(name,text,task)

    def test_alternative_label_still_requires_correct_full_relationship_and_repair(self):
        def distort(value):
            if isinstance(value,list):return [distort(v) for v in value]
            if isinstance(value,dict):return {k:distort(v) for k,v in value.items()}
            return value*2 if isinstance(value,(int,float)) else value
        with tempfile.TemporaryDirectory() as folder:
            for task,(field,names) in ALTERNATIVES.items():
                for visual in (False,True):
                    p=get_robot_free_plugin(task)
                    lab=(p.create_visual_lab if visual else p.create_lab)(seed=7,difficulty='L3',output_dir=folder)
                    answer=p.reference_solve(lab)
                    self.assertEqual(answer[field],'other',(task,visual,answer))
                    good=p.evaluate_episode(lab,answer)
                    self.assertTrue(good['passed'],(task,visual,good['reason']))
                    field_to_change=next(k for k in answer if 'coefficients' in k or k.startswith('admittance_'))
                    wrong=copy.deepcopy(answer);wrong[field_to_change]=distort(wrong[field_to_change])
                    self.assertFalse(p.evaluate_episode(lab,wrong)['passed'],(task,field_to_change))
                    wrong=copy.deepcopy(answer)
                    enum=next(t for t in get_task_config(task).tools if t['name']=='submit')['parameters']['properties'][field]['enum']
                    wrong[field]=next(name for name in enum if name!='other')
                    self.assertFalse(p.evaluate_episode(lab,wrong)['passed'],task)

    def test_other_is_not_a_catch_all_for_known_reference_faults(self):
        from phybench.core.public_diagnosis import same
        for task,(field,names) in ALTERNATIVES.items():
            self.assertTrue(all(same(task,'other',name) for name in names))
            enum=next(t for t in get_task_config(task).tools if t['name']=='submit')['parameters']['properties'][field]['enum']
            self.assertTrue(all(not same(task,'other',name) for name in enum if name!='other'))


if __name__=='__main__':unittest.main()
