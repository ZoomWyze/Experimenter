"""The ordinary runner accepts factories that forward named lab arguments."""
import tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from phybench.robot_free.runner import run_episode


class FactorySignatureTests(unittest.TestCase):
    def test_explicit_difficulty_factory_still_receives_level(self):
        captured={}
        def factory(seed,output_dir,difficulty=None):
            captured['difficulty']=difficulty
            raise RuntimeError('explicit factory reached')
        with tempfile.TemporaryDirectory() as directory:
            with patch('phybench.robot_free.runner.get_robot_free_plugin',return_value=SimpleNamespace(create_lab=factory)):
                with self.assertRaisesRegex(RuntimeError,'explicit factory reached'):
                    run_episode(task_id='test',seed=7,difficulty='L4',output_dir=Path(directory))
            self.assertEqual(captured['difficulty'],'L4')

    def test_keyword_forwarding_factory_receives_level_before_lab_creation(self):
        captured={}
        def factory(**kwargs):
            captured.update(kwargs)
            raise RuntimeError('factory reached')
        with tempfile.TemporaryDirectory() as directory:
            plugin=SimpleNamespace(create_lab=factory)
            with patch('phybench.robot_free.runner.get_robot_free_plugin',return_value=plugin):
                with self.assertRaisesRegex(RuntimeError,'factory reached'):
                    run_episode(task_id='test',seed=7,difficulty='L4',output_dir=Path(directory))
            self.assertEqual(captured['difficulty'],'L4')
            self.assertEqual(captured['seed'],7)

    def test_factory_without_level_or_keyword_forwarding_is_rejected(self):
        def factory(seed,output_dir):raise AssertionError('must not run')
        with tempfile.TemporaryDirectory() as directory:
            with patch('phybench.robot_free.runner.get_robot_free_plugin',return_value=SimpleNamespace(create_lab=factory)):
                with self.assertRaisesRegex(ValueError,'does not define difficulty levels'):
                    run_episode(task_id='test',seed=7,difficulty='L4',output_dir=Path(directory))

if __name__=='__main__':unittest.main()
