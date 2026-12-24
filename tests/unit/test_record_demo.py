import tempfile
import unittest
from pathlib import Path
from unittest import mock

from phybench.tasks.gravity import robot_free as gravity_robot_free
from tools.tasks.record_demo import MAX_SEQUENCE_CHUNK, plan


def _captures(step, mode):
    return [command["capture"] for command in step["commands"] if command.get("capture", {}).get("capture_mode") == mode]


class RecordDemoPlanTests(unittest.TestCase):
    def test_long_replays_are_split_into_chunks(self):
        # Two seconds at 60 fps is longer than one chunk, so the drop is captured in two parts.
        long_drop = {"release_apple": {"view": "measurement", "fps": 60, "play_fps": 15, "seconds": 2.0}}
        with tempfile.TemporaryDirectory() as directory, mock.patch.object(gravity_robot_free, "DEMO_SHOTS", long_drop):
            board = plan("gravity", seed=0, difficulty="L1", workdir=Path(directory))
        self.assertTrue(board["evaluation"]["passed"])
        drops = [step for step in board["steps"] if step["name"] == "release_apple"]
        self.assertTrue(drops)
        for step in drops:
            chunks = _captures(step, "sequence")
            self.assertEqual(sum(chunk["frame_count"] for chunk in chunks), 120)
            self.assertTrue(all(chunk["frame_count"] <= MAX_SEQUENCE_CHUNK for chunk in chunks))
            self.assertEqual([chunk["start_s"] for chunk in chunks], [index * MAX_SEQUENCE_CHUNK / 60 for index in range(len(chunks))])
            # Follow-up captures must leave the scene untouched.
            self.assertTrue(all(not command["result"]["success"] for command in step["commands"][1:]))

    def test_every_capturing_step_shows_the_overview_and_the_instruments(self):
        with tempfile.TemporaryDirectory() as directory:
            board = plan("circuit", seed=0, difficulty="L1", workdir=Path(directory))
        self.assertTrue(board["evaluation"]["passed"])
        for step in board["steps"]:
            stills = _captures(step, "views")
            if step["name"] in {"set_rheostat", "close_switch", "open_switch"}:
                self.assertEqual(stills[0]["views"], ["overview", "voltmeter", "ammeter"])
            elif step["name"] in {"state_hypothesis", "submit"}:
                self.assertEqual(stills, [])

    def test_privileged_reads_are_logged_and_recorder_cameras_are_labelled(self):
        with tempfile.TemporaryDirectory() as directory:
            board = plan("refraction", seed=0, difficulty="L1", workdir=Path(directory))
        privileged = [step for step in board["steps"] if step["privileged"]]
        self.assertEqual({step["name"] for step in privileged}, {"read_ray_points"})
        self.assertTrue(all(step["commands"] == [] for step in privileged))
        self.assertEqual([step["index"] for step in board["steps"]], list(range(1, len(board["steps"]) + 1)))
        emissions = [step for step in board["steps"] if step["name"] == "emit_laser"]
        self.assertTrue(emissions)
        self.assertTrue(all(step["view_source"] == "recorder" for step in emissions))

    def test_agent_views_come_from_the_labs_capture_requests(self):
        with tempfile.TemporaryDirectory() as directory:
            board = plan("titration", seed=0, difficulty="L1", workdir=Path(directory))
        additions = [step for step in board["steps"] if step["name"] == "add_titrant"]
        self.assertTrue(additions)
        self.assertTrue(all(step["view_source"] == "agent" for step in additions))
        self.assertFalse(any(step["privileged"] for step in board["steps"]))

    def test_gravity_drops_are_replayed_at_the_measurement_camera(self):
        with tempfile.TemporaryDirectory() as directory:
            board = plan("gravity", seed=0, difficulty="L1", workdir=Path(directory))
        drops = [step for step in board["steps"] if step["name"] == "release_apple"]
        self.assertTrue(drops)
        for step in drops:
            chunks = _captures(step, "sequence")
            self.assertEqual(len(chunks), 1)
            self.assertEqual(chunks[0]["view"], "measurement")
            self.assertLessEqual(chunks[0]["frame_count"], MAX_SEQUENCE_CHUNK)


if __name__ == "__main__":
    unittest.main()
