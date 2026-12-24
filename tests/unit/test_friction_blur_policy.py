"""Formal friction instruments stay clear; obsolete blur settings fail visibly."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image
from phybench.tasks.friction import config, instrument_panel, robot_free, visual


class FrictionBlurPolicyTests(unittest.TestCase):
    def test_legacy_per_level_blur_is_rejected_instead_of_silently_ignored(self):
        source = Path(config.__file__).parent / 'configs/result_only_v3.json'
        settings, _ = config.load_friction_config(source)
        self.assertNotIn('optical_blur_px', settings['visual'])
        settings['visual']['optical_blur_px'] = {'L1': 0., 'L2': .35, 'L3': .2}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/'legacy.json'
            path.write_text(json.dumps(settings), encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'optical_blur_px is obsolete'):
                config.load_friction_config(path)

    def test_real_instrument_artwork_never_applies_blur_at_any_level(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(
                visual.ImageFilter, 'GaussianBlur', wraps=visual.ImageFilter.GaussianBlur) as blur:
            for level in ('L1', 'L2', 'L3', 'L4'):
                lab = robot_free.create_visual_lab(seed=7, difficulty=level, output_dir=Path(directory)/level)
                robot_free.reference_solve(lab)
                records = lab.scene_state()['instruments']
                self.assertEqual(set(records), {'inclination_dial', 'static_motion', 'stroboscopic_motion'})
                for view, record in records.items():
                    path = Path(directory)/level/f'{view}.png'
                    instrument_panel.render_instrument(path, view, record)
                    with Image.open(path) as image:
                        self.assertGreaterEqual(image.width, 1280)
                        self.assertGreaterEqual(image.height, 800)
            blur.assert_not_called()
