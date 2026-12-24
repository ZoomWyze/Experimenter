"""Readability regressions for calibrated dial geometry and flame materials."""
import math
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

from phybench.tasks.friction.visual import angle_position_px, render_angle_png, MARKER


class AngleDialTests(unittest.TestCase):
    def test_full_range_and_half_degree_divisions_are_resolvable(self):
        points = [angle_position_px(i / 2) for i in range(91)]
        self.assertAlmostEqual(points[0][1], points[-1][1])
        self.assertLess(points[0][0], points[-1][0])
        # At the 1280px artwork width each half-degree gets >=17 pixels.
        for a, b in zip(points, points[1:]):
            self.assertGreater(math.dist(a, b), 17)
        # Independent inverse of the physical angle -> enlarged scale mapping.
        for i, (x, y) in enumerate(points):
            displayed = (180 - math.degrees(math.atan2(660-y, x-640))) / 4
            self.assertAlmostEqual(displayed, i/2, places=10)

    def test_needle_tip_tracks_subdivisions_and_endpoints(self):
        with tempfile.TemporaryDirectory() as directory:
            for angle in (0, .25, .5, 22.5, 23.25, 44.75, 45):
                path = Path(directory) / 'dial.png'
                render_angle_png(path, angle_deg=angle, capture_index=1)
                with Image.open(path) as im:
                    self.assertEqual(im.size, (1280, 800))
                    x, y = angle_position_px(angle, 487)
                    crop = np.asarray(im)[int(y)-2:int(y)+3, int(x)-2:int(x)+3]
                    self.assertTrue(np.any(np.all(crop == MARKER, axis=2)), angle)




if __name__ == '__main__':
    unittest.main()
