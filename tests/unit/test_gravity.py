from tests.unit.outcome_cases import assert_outcome_case
import json
import math
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock

import numpy as np
from PIL import Image
from phybench.tasks import get_task

from phybench.tasks.gravity.isaac_scene import GravityIsaacScene
from phybench.tasks.gravity.evaluator import READING_GATES
from phybench.tasks.gravity.robot_free import (
    APPLE_REST_HEIGHT_M,
    RULER_TICKS_XY,
    RULER_ZERO_Z,
    create_lab,
    create_visual_lab,
    evaluate_episode,
    reference_solve,
    ruler_reading_m,
    stopwatch_reading_s,
)


LEVELS = ("L1", "L2", "L3", "L4")
GUESS_SEEDS = range(300)


def _image_row(point, camera) -> float:
    """Vertical image coordinate of a world point for a look-at camera with world Z up."""

    eye, target = (np.asarray(value, dtype=float) for value in camera)
    forward = (target - eye) / np.linalg.norm(target - eye)
    right = np.cross(forward, (0.0, 0.0, 1.0))
    right /= np.linalg.norm(right)
    up = np.cross(right, forward)
    offset = np.asarray(point, dtype=float) - eye
    return float(offset @ up / (offset @ forward))


def _drop_and_observe(lab, height, tag="drop"):
    lab.set_drop_height(height)
    drop_id = lab.release_apple()["observation"]["drop_id"]
    if lab.visual_only:
        arguments = {"view": "measurement", "drop_id": drop_id, "capture_mode": "sequence", "frame_count": 36, "fps": 30, "tag": tag}
        result = lab.observe(**arguments)
        lab.on_capture_succeeded("observe", arguments, result["observation"])
    else:
        lab.read_trajectory(drop_id=drop_id)
    return drop_id


def _solved(factory, seed, level, directory):
    lab = factory(seed=seed, output_dir=Path(directory), difficulty=level)
    reference_solve(lab)
    return lab


class GravityTaskTests(unittest.TestCase):
    def test_apparatus_asset_inventory_excludes_alternate_experiments(self):
        repository = Path(__file__).resolve().parents[2]
        source = repository / "assets" / "gravity" / "source"
        expected = {
            "apple.usda",
            "precision_ruler.usda",
            "release_module.usda",
            "imaging_rig.usda",
            "calibration_safety.usda",
            "catch_tray.usda",
        }
        self.assertTrue(expected.issubset({path.name for path in source.iterdir()}))
        forbidden = ("pendulum", "inclined", "incline", "atwood", "cart")
        self.assertFalse(any(any(word in path.name.lower() for word in forbidden) for path in source.iterdir()))

    def test_reference_agent_passes_all_gradients_on_both_tracks(self):
        for factory in (create_lab, create_visual_lab):
            for difficulty in LEVELS:
                for seed in range(5):
                    with self.subTest(track=factory.__name__, difficulty=difficulty, seed=seed), tempfile.TemporaryDirectory() as directory:
                        lab = _solved(factory, seed, difficulty, directory)
                        result = evaluate_episode(lab, lab.submitted_answer)
                        self.assertTrue(result["passed"], result["reason"])
                        self.assertEqual(result["version"], get_task("gravity").metadata["version"])

    def test_optional_measurement_report_is_not_required(self):
        assert_outcome_case(self, 'gravity', 'no_report')

    def test_public_setup_is_the_same_at_every_level(self):
        with tempfile.TemporaryDirectory() as directory:
            setups = {json.dumps(create_lab(seed=3, output_dir=Path(directory) / level, difficulty=level).public_setup(), sort_keys=True) for level in LEVELS}
        self.assertEqual(len(setups), 1)

    def test_new_height_is_pending_while_the_last_drop_stays_replayable(self):
        with tempfile.TemporaryDirectory() as directory:
            lab = create_visual_lab(seed=0, output_dir=Path(directory), difficulty="L1")
            lab.set_drop_height(0.75)
            lab.release_apple()
            first = lab.scene_state()
            self.assertNotIn("pending_height_m", first)
            lab.set_drop_height(1.15)
            state = lab.scene_state()
            # Observing drop 0 after choosing the next height must still replay drop 0.
            self.assertEqual(state["drop_id"], 0)
            self.assertEqual(state["trajectory_t_s"], first["trajectory_t_s"])
            self.assertEqual(state["pending_height_m"], 1.15)
            self.assertTrue(lab.observe(view="measurement", drop_id=0, capture_mode="sequence", frame_count=36, fps=30)["success"])
            lab.release_apple()
            state = lab.scene_state()
            self.assertEqual(state["drop_id"], 1)
            self.assertNotIn("pending_height_m", state)

    def test_only_the_latest_drop_can_be_observed(self):
        with tempfile.TemporaryDirectory() as directory:
            lab = create_visual_lab(seed=0, output_dir=Path(directory), difficulty="L1")
            lab.set_drop_height(0.75)
            lab.release_apple()
            lab.release_apple()
            self.assertFalse(lab.observe(view="measurement", drop_id=0)["success"])
            self.assertTrue(lab.observe(view="measurement", drop_id=1)["success"])
            self.assertTrue(lab.observe(view="measurement", drop_id=-1)["success"])

    def test_measurement_after_a_new_height_still_shows_the_landed_drop(self):
        with tempfile.TemporaryDirectory() as directory:
            lab = create_visual_lab(seed=0, output_dir=Path(directory), difficulty="L1")
            lab.set_drop_height(0.75)
            lab.release_apple()
            lab.set_drop_height(1.15)
            arguments = {"view": "measurement", "drop_id": 0}
            observation = lab.observe(**arguments)
            # Isaac renders this state for the single still: landed apple, final stopwatch reading.
            state = lab.scene_state()
            self.assertEqual(state["drop_id"], 0)
            self.assertNotIn("pending_height_m", state)
            lab.on_capture_succeeded("observe", arguments, observation["observation"])
            self.assertEqual(lab.scene_state()["pending_height_m"], 1.15)
            self.assertIn(0, lab.observed_drops)
            duration = lab.drops[0]["trajectory"]["duration_s"]
            self.assertEqual(
                [{key: value for key, value in row.items() if key != "sequence"} for row in lab.displayed],
                [{
                    "drop_id": lab.drops[0]["drop_id"],
                    "time_s": stopwatch_reading_s(duration),
                    "height_m": ruler_reading_m(APPLE_REST_HEIGHT_M),
                    "landed": True,
                    "source": "observe:measurement",
                    "frame_index": 0,
                }],
            )
            self.assertGreaterEqual(lab.displayed[0]["sequence"], lab._drops[0]["release_sequence"])

    def test_overview_images_are_not_readings(self):
        with tempfile.TemporaryDirectory() as directory:
            lab = create_visual_lab(seed=0, output_dir=Path(directory), difficulty="L1")
            lab.set_drop_height(0.75)
            lab.release_apple()
            for arguments in ({"view": "overview"}, {"view": "overview", "capture_mode": "sequence", "frame_count": 36}):
                lab.on_capture_succeeded("observe", arguments, lab.observe(**arguments)["observation"])
            self.assertEqual(lab.displayed, [])
            self.assertEqual(lab.observed_drops, set())

    def test_sequence_frames_follow_the_replay_and_hold_at_landing(self):
        with tempfile.TemporaryDirectory() as directory:
            lab = create_visual_lab(seed=2, output_dir=Path(directory), difficulty="L1")
            _drop_and_observe(lab, 1.15)
            trajectory = lab.drops[0]["trajectory"]
            frames = lab.displayed
            self.assertEqual(len(frames), 36)
            for index, frame in enumerate(frames):
                time_s = min(index / 30.0, trajectory["duration_s"])
                height = max(float(np.interp(time_s, trajectory["t_s"], trajectory["height_m"])), APPLE_REST_HEIGHT_M)
                self.assertEqual(frame["time_s"], round(time_s, 3))
                self.assertAlmostEqual(frame["height_m"], round(round(ruler_reading_m(height)/.005)*.005,3), places=12)
                self.assertEqual(frame["landed"], index / 30.0 >= trajectory["duration_s"])
            self.assertTrue(frames[-1]["landed"])
            self.assertFalse(frames[0]["landed"])

    def test_cli_samples_are_the_displayed_values(self):
        with tempfile.TemporaryDirectory() as directory:
            lab = create_lab(seed=2, output_dir=Path(directory), difficulty="L2")
            lab.set_drop_height(1.0)
            lab.release_apple()
            sampled = lab.read_trajectory(drop_id=0, sample_hz=30)["observation"]
            displayed = lab.displayed
        self.assertEqual([row["time_s"] for row in displayed], sampled["t_s"])
        self.assertEqual([row["height_m"] for row in displayed], sampled["height_m"])
        self.assertEqual(len(displayed), 36)
        self.assertTrue(displayed[-1]["landed"])
        self.assertFalse(displayed[0]["landed"])


class GravityDisplayTests(unittest.TestCase):
    def test_closeups_preserve_alignment_and_only_credit_visible_frames(self):
        scene = GravityIsaacScene.__new__(GravityIsaacScene)
        for view in ('measurement_upper','measurement_lower'):
            camera = scene.camera_view(view)
            self.assertEqual(camera[0][0],camera[1][0])
            self.assertEqual(camera[0][2],camera[1][2])
        with tempfile.TemporaryDirectory() as directory:
            lab = create_visual_lab(seed=7,difficulty='L2',output_dir=Path(directory))
            lab.set_drop_height(2.25);lab.release_apple()
            counts = []
            for view in ('measurement_upper','measurement_lower'):
                args = dict(view=view,capture_mode='sequence',frame_count=36,fps=30)
                result = lab.observe(**args)
                self.assertTrue(result['success'])
                before = len(lab._displayed)
                lab.on_capture_succeeded('observe',args,result['observation'])
                rows = lab._displayed[before:]
                counts.append(len(rows))
                self.assertTrue(rows)
                low,high = GravityIsaacScene.closeup_height_ranges[view]
                self.assertTrue(all(low <= row['height_m'] <= high for row in rows))
            self.assertLess(counts[0],36)

    def test_centre_index_follows_apple_without_changing_trajectory(self):
        scene = GravityIsaacScene(MagicMock())
        scene.centre_index = MagicMock()
        for height in (0., .55, 1.11, 2.25):
            scene._move_apple(height)
            position = scene.centre_index.set_world_pose.call_args.args[0]
            np.testing.assert_allclose(position, [.052, 0., scene.ruler_zero_z + height])
            self.assertLess(position[0] + .020, scene.ruler_left_x)

    def test_stopwatch_shows_whole_milliseconds(self):
        self.assertEqual(stopwatch_reading_s(0.39449), 0.394)
        self.assertEqual(stopwatch_reading_s(0.3946), 0.395)
        self.assertEqual(stopwatch_reading_s(-0.1), 0.0)
        self.assertEqual(stopwatch_reading_s(250.0), 99.999)

    def test_display_constants_match_the_isaac_scene(self):
        scene = GravityIsaacScene(MagicMock())
        self.assertAlmostEqual(APPLE_REST_HEIGHT_M, scene.apple_rest_height_m, places=12)
        self.assertEqual(RULER_ZERO_Z, scene.ruler_zero_z)
        self.assertEqual(RULER_TICKS_XY, (scene.ruler_left_x, scene.ruler_tick_face_y))
        # The resting apple sits on the catch surface with its centre at the ruler zero.
        self.assertAlmostEqual(scene.catch_surface_z + scene.apple_half_extent_z, RULER_ZERO_Z, places=12)

    def test_release_magnet_stays_with_the_drop_being_shown(self):
        with tempfile.TemporaryDirectory() as directory:
            lab = create_visual_lab(seed=0, output_dir=Path(directory), difficulty="L1")
            scene = GravityIsaacScene(MagicMock())
            heads = []
            scene._set_release_head = heads.append
            lab.set_drop_height(1.75)
            scene.sync(lab.scene_state())
            self.assertEqual(heads[-1], 1.75)
            lab.release_apple()
            scene.sync(lab.scene_state())
            scene.update_animation()
            self.assertEqual(heads[-1], 1.75)
            # A lower height is set before the last drop is replayed.
            lab.set_drop_height(0.75)
            scene._drop_started_at = None
            scene.sync(lab.scene_state())
            self.assertEqual(heads[-1], 0.75)
            scene.begin_capture_replay()
            scene.capture_at(0.2)
            self.assertEqual(heads[-1], 1.75)
            scene.end_capture_replay()
            self.assertEqual(heads[-1], 0.75)

    def test_measurement_camera_looks_across_the_ruler_without_sideways_tilt(self):
        eye, target = (np.asarray(value, dtype=float) for value in GravityIsaacScene.measurement_camera)
        self.assertEqual(eye[0], target[0])
        self.assertEqual(eye[2], target[2])

    def test_ruler_reading_is_level_with_the_apple_centre_in_the_image(self):
        camera = GravityIsaacScene.measurement_camera
        for height in (APPLE_REST_HEIGHT_M, 0.6, 1.2, 1.8, 2.25):
            with self.subTest(height=height):
                reading = ruler_reading_m(height)
                apple = _image_row((0.0, 0.0, RULER_ZERO_Z + height), camera)
                tick = _image_row((*RULER_TICKS_XY, RULER_ZERO_Z + reading), camera)
                self.assertAlmostEqual(apple, tick, places=12)
                self.assertEqual(reading, height)

    def test_ruler_zero_and_tick_front_are_in_the_apple_plane(self):
        context = MagicMock()
        GravityIsaacScene(context)
        boxes = {call.args[0].split("/")[-1]: call.args for call in context.box.call_args_list}
        face = boxes["Face"]
        tick = boxes["Tick000"]
        self.assertEqual(tick[1][1] - tick[2][1] / 2, 0.0)
        self.assertLess(tick[1][1] - tick[2][1] / 2,
                        face[1][1] - face[2][1] / 2)
        self.assertEqual(ruler_reading_m(0), 0)


class GravityVisualTrackTests(unittest.TestCase):
    def test_final_result_contract_has_no_process_gates(self):
        assert_outcome_case(self, 'gravity', 'contract')

    def test_visual_track_hides_numeric_trajectory(self):
        with tempfile.TemporaryDirectory() as directory:
            lab = create_visual_lab(seed=0, output_dir=Path(directory), difficulty="L1")
            lab.set_drop_height(1.2)
            released = lab.release_apple()
            self.assertTrue(released["success"])
            self.assertNotIn("t_s", json.dumps(released))
            self.assertFalse(released["observation"]["numeric_trajectory_available"])
            observe = lab.observe(drop_id=0, tag="first", frame_count=24)
            self.assertTrue(observe["success"])
            self.assertNotIn("t_s", json.dumps(observe))
            self.assertFalse(lab.read_trajectory()["success"])

    def test_calibrated_visual_fallback_contains_ruler_and_apple_frames(self):
        with tempfile.TemporaryDirectory() as directory:
            lab = create_visual_lab(seed=1, output_dir=Path(directory), difficulty="L3")
            lab.set_drop_height(1.5)
            lab.release_apple()
            capture = lab.render_measurement_capture(tag="drop", frame_count=24)
            with Image.open(capture["image_path"]) as image:
                self.assertEqual(image.format, "PNG")
                self.assertEqual(image.size, (1440, 920))


if __name__ == "__main__":
    unittest.main()
