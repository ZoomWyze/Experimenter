import json
import math
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from phybench.tasks.refraction.robot_free import create_lab, create_visual_lab


def capture_measurement(lab, *, wavelength, angle):
    lab.set_wavelength(wavelength)
    lab.set_incident_angle(angle)
    lab.emit_laser()
    result = lab.observe(view="measurement", tag=f"w{wavelength}_a{angle}")
    args={"view":"measurement", "tag":f"w{wavelength}_a{angle}"}
    observation={**result["observation"],"image_path":str(lab.frame_dir/'fixture.png')}
    lab.on_capture_prepared("observe",args,observation)
    lab.on_model_images_selected("observe",args,[observation])
    lab.on_model_inputs_delivered()


class RefractionGradientTests(unittest.TestCase):
    def test_visual_track_never_returns_numeric_refracted_angle(self):
        with tempfile.TemporaryDirectory() as directory:
            lab = create_visual_lab(seed=0, output_dir=directory, difficulty="L1")
            lab.emit_laser()
            result = lab.observe(view="measurement", tag="first")
            capture = lab.capture_request("observe", {"view": "measurement", "tag": "first"}, result)
            public = json.dumps(result)
            transcript = json.dumps(lab.transcript)
        self.assertEqual(capture, {"view": "measurement", "tag": "first"})
        self.assertNotIn("refracted_angle", public)
        self.assertNotIn("medium_refractive_index", public)
        self.assertNotIn("refracted_angle", transcript)
        self.assertNotIn("medium_refractive_index", transcript)

    def test_l2_produces_exactly_one_seeded_visual_outlier(self):
        with tempfile.TemporaryDirectory() as directory:
            lab = create_visual_lab(seed=3, output_dir=directory, difficulty="L2")
            for index in range(7):
                capture_measurement(lab, wavelength=650, angle=25 + index)
            rows = lab.measurements
        self.assertEqual(sum(bool(row["is_outlier"]) for row in rows), 1)
        self.assertEqual(lab.truth()["contains_single_outlier"], True)

    def test_displayed_rays_stay_between_the_normal_and_the_interface(self):
        # 0.02 degrees below the critical angle the true ray is at about 88 degrees, where an
        # outlier offset or display noise would push it past 90 degrees.
        for seed in range(40):
            with self.subTest(seed=seed), tempfile.TemporaryDirectory() as directory:
                lab = create_lab(seed=seed, output_dir=Path(directory), difficulty="L2")
                index = lab.truth()["refractive_indices"]["650"]
                critical = math.degrees(math.asin(1.0 / index))
                lab.set_incident_side("medium_to_air")
                lab.set_wavelength(650)
                lab.set_incident_angle(round(critical - 0.02, 2))
                lab.emit_laser()
                for _ in range(4):
                    lab.read_ray_points()
                rows = lab.measurements
                self.assertTrue(any(row["is_outlier"] for row in rows))
                for row in rows:
                    self.assertGreater(row["displayed_refracted_angle_deg"], 0.0)
                    self.assertLessEqual(row["displayed_refracted_angle_deg"], 89.5)

    def test_cli_l2_exposes_one_coordinate_outlier_without_truth_leakage(self):
        with tempfile.TemporaryDirectory() as directory:
            lab = create_lab(seed=3, output_dir=directory, difficulty="L2")
            public_results = []
            for index in range(7):
                lab.set_incident_angle(20 + index)
                lab.emit_laser()
                public_results.append(lab.read_ray_points())
        self.assertTrue(lab.truth()["contains_single_outlier"])
        self.assertEqual(sum(bool(row["is_outlier"]) for row in lab.measurements), 1)
        self.assertNotIn("is_outlier", json.dumps(public_results))

    def test_both_tracks_show_the_same_rays(self):
        settings = [(650, 20), (650, 40), (532, 30), (450, 60), (450, 60)]
        with tempfile.TemporaryDirectory() as directory:
            numeric = create_lab(seed=6, output_dir=f"{directory}/cli", difficulty="L2")
            visual = create_visual_lab(seed=6, output_dir=f"{directory}/visual", difficulty="L2")
            for wavelength, angle in settings:
                numeric.set_wavelength(wavelength)
                numeric.set_incident_angle(angle)
                numeric.emit_laser()
                numeric.read_ray_points()
                capture_measurement(visual, wavelength=wavelength, angle=angle)
        shown = [row["displayed_refracted_angle_deg"] for row in numeric.measurements]
        self.assertEqual(shown, [row["displayed_refracted_angle_deg"] for row in visual.measurements])
        self.assertEqual(sum(row["is_outlier"] for row in numeric.measurements), 1)

    def test_visual_track_has_no_numeric_read_tool(self):
        from phybench.studio.catalog import TASKS

        names = {tool["name"] for tool in TASKS["refraction"].tools}
        self.assertNotIn("read_ray_points", names)
        with tempfile.TemporaryDirectory() as directory:
            help_tools = create_visual_lab(seed=0, output_dir=directory).help()["observation"]["tools"]
        self.assertNotIn("read_ray_points", help_tools)

    def test_fallback_measurement_renderer_is_calibrated_png(self):
        with tempfile.TemporaryDirectory() as directory:
            lab = create_visual_lab(seed=0, output_dir=directory, difficulty="L3")
            lab.set_wavelength(450)
            lab.set_incident_angle(45)
            lab.emit_laser()
            capture = lab.render_measurement_capture("blue_45")
            image_path = Path(capture["image_path"])
            with Image.open(image_path) as image:
                self.assertEqual(image.format, "PNG")
                self.assertEqual(image.size, (1280, 960))
        self.assertTrue(capture["visual_reading_only"])


if __name__ == "__main__":
    unittest.main()
