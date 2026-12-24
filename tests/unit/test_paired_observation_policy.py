"""Cross-track observation checks without privileged reference fitting."""
import tempfile
from pathlib import Path

from phybench.tasks.gravity.robot_free import create_lab, create_visual_lab
from phybench.tasks.titration.robot_free import create_lab as titration_lab


def test_gravity_common_sample_grid():
    for level in ('L1', 'L2', 'L3'):
        with tempfile.TemporaryDirectory() as directory:
            numeric = create_lab(seed=17, output_dir=Path(directory) / 'n', difficulty=level)
            visual = create_visual_lab(seed=17, output_dir=Path(directory) / 'v', difficulty=level)
            for height in (0.6, 1.5, 2.2):
                for lab in (numeric, visual):
                    lab.set_drop_height(height)
                    lab.release_apple()
                result = numeric.read_trajectory()['observation']
                frames = visual._frames(visual._drops[-1], 'sequence', 36, 30)
                assert result['t_s'] == [frame['time_s'] for frame in frames]
                assert result['height_m'] == [frame['height_m'] for frame in frames]
                assert len(frames) == 36
            assert not numeric.read_trajectory(sample_hz=240)['success']


def test_titration_no_true_ph_colour_channel():
    with tempfile.TemporaryDirectory() as directory:
        lab = titration_lab(seed=17, output_dir=directory, difficulty='L2')
        prepared = lab.prepare_sample()
        assert 'solution_color' not in prepared.get('observation', {})
        before = lab.scene_state()
        lab.add_indicator('phenolphthalein')
        for _ in range(10):
            result = lab.add_titrant(1.0)
            assert 'solution_color' not in result.get('observation', {})
            scene = lab.scene_state()
            assert scene['solution_rgb'] == before['solution_rgb']
            assert scene['solution_strength'] == before['solution_strength']
