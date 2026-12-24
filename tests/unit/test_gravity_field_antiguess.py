"""Reject a full acquisition-grid forgery, even after all observations were taken."""
import tempfile
import unittest
from pathlib import Path

import numpy as np

from phybench.tasks.gravity.model import GravityModel
from phybench.tasks.gravity.robot_free import create_lab, create_visual_lab, evaluate_episode


def fixed_trajectory(height, drop_id):
    # Public 160 Hz semi-implicit Euler convention, deliberately fixed at Earth's
    # textbook value. Never inspect the episode's truth or returned readings.
    dt = 1 / 160
    times, positions, velocity = [0.0], [height], 0.0
    while positions[-1] > 0:
        velocity += 9.8 * dt
        positions.append(max(0.0, positions[-1] - velocity * dt))
        times.append(times[-1] + dt)
    samples = [min(i / 30, times[-1]) for i in range(36)]
    return [{"drop_id": drop_id, "time_s": round(t, 3),
             "height_m": float(np.interp(t, times, positions))} for t in samples]


def forged_episode(factory, seed, level, directory):
    lab = factory(seed=seed, difficulty=level, output_dir=directory)
    lab.state_hypothesis("Fixed textbook gravity", "A calibrated constant-g trajectory")
    rows = []
    for height in (.75, 1.15, 1.55, 1.95):
        lab.set_drop_height(height)
        drop_id = lab.release_apple()["observation"]["drop_id"]
        if lab.visual_only:
            arguments = dict(view="measurement", drop_id=drop_id,
                             capture_mode="sequence", frame_count=36, fps=30)
            result = lab.observe(**arguments)
            lab.on_capture_succeeded("observe", arguments, result["observation"])
        else:
            lab.read_trajectory(drop_id=drop_id)
        rows.extend(fixed_trajectory(height, drop_id))
    lab.submit(gravity_constant=True, conclusion='Constant gravity.', g_estimate_m_s2=9.8, g_unit='m/s^2', reasoning='Assumed textbook value.', measurements=rows)
    return evaluate_episode(lab, lab.submitted_answer)


class GravityFieldAntiGuessTests(unittest.TestCase):
    def test_paired_baseline_fields_and_acquisition_reachability(self):
        for seed in range(300):
            a = GravityModel(seed=seed, difficulty="L1")
            b = GravityModel(seed=seed, difficulty="L2")
            self.assertEqual(a.parameters.base_g_m_s2, b.parameters.base_g_m_s2)
            self.assertEqual(a.simulate_drop(2.25), b.simulate_drop(2.25))
            # At the slowest field, the longest drop still lands within 36 frames.
            self.assertLessEqual(a.longest_fall_s(), 35 / 30)

    def test_full_grid_fixed_g_forgery_rarely_passes(self):
        counts = {}
        with tempfile.TemporaryDirectory() as directory:
            for factory in (create_lab, create_visual_lab):
                for level in ("L1", "L2", "L3"):
                    passed = sum(forged_episode(factory, seed, level, Path(directory))["passed"]
                                 for seed in range(60))
                    counts[f"{factory.__name__}/{level}"] = passed
                    with self.subTest(track=factory.__name__, level=level):
                        self.assertLessEqual(passed, 12, counts)
        print("Full-grid fixed-g forgery passes / 60:", counts, flush=True)


if __name__ == "__main__":
    unittest.main()
