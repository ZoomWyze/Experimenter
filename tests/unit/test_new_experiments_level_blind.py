"""Explicit checks for new tasks that remain excluded from ready-task sweeps."""
import json,tempfile,unittest
from pathlib import Path
from tests.unit.test_level_blind import _model_inputs,_keys,_strings,LEVEL_KEYS,LEVEL_TEXT
from phybench.robot_free.plugins import get_robot_free_plugin
from phybench.studio.catalog import TASKS

class NewExperimentBlindTests(unittest.TestCase):
 def test_explicit_new_task_blindness(self):
  for task_id in ('cantilever_elasticity_identification','column_chromatography_prep',
                  'protein_working_solution_prep','recrystallization_prep','isopentyl_acetate_prep',
                  'restriction_map_identification','hysteresis_memory_identification'):
   task=TASKS[task_id]
   self.assertIsNone(LEVEL_TEXT.search(task.task_prompt+json.dumps(task.tools)))
   helps=set()
   for entry in task.difficulties:
    level=entry['id']
    with tempfile.TemporaryDirectory() as directory:
     root=Path(directory)/'session'
     lab=get_robot_free_plugin(task_id).create_visual_lab(seed=3,output_dir=root,difficulty=level)
     helps.add(json.dumps(lab.help(),sort_keys=True))
     for result in _model_inputs(task_id,level,root):
      self.assertFalse(LEVEL_KEYS & set(_keys(result)),result)
      for value in _strings(result):
       self.assertIsNone(LEVEL_TEXT.search(value),value)
       self.assertNotIn(str(root),value)
   self.assertEqual(len(helps),1)
