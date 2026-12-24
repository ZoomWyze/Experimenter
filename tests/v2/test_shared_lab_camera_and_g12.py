"""Unit tests for shared-lab camera flexibility (inspect_station / inspect_view) and F02 invariants."""

from __future__ import annotations

import unittest

from phybench_v2.core.visual_events import VisualEventStore
from phybench_v2.labs import open_task_lab
from phybench_v2.labs.camera import (
    MAX_ELEVATION_DEG,
    MAX_FOCAL_MM,
    MAX_ROOM_DIST_M,
    MIN_CLEARANCE_M,
    MIN_ELEVATION_DEG,
    MIN_FOCAL_MM,
    inspect_station,
    inspect_view,
)
from phybench_v2.labs.shared_scene import SHARED_LAB_SCENES


class TestSharedLabCameraAndG12(unittest.TestCase):
    def test_all_49_stations_have_valid_inspect_station_pose(self) -> None:
        count = 0
        for lab_id, scene in SHARED_LAB_SCENES.items():
            for st in scene.stations:
                pose = inspect_station(lab_id, st.instrument_id)
                self.assertEqual(pose.station_id, st.instrument_id)
                self.assertGreaterEqual(pose.distance_m, MIN_CLEARANCE_M)
                self.assertGreater(pose.eye_m[2], pose.target_m[2])
                d = pose.to_dict()
                self.assertFalse(d["clock_advanced"])
                self.assertTrue(d["shared_event"])
                count += 1
        self.assertEqual(count, 49)

    def test_inspect_view_clamps_out_of_bounds_parameters(self) -> None:
        p_near = inspect_view("lab1_electrical", "analog_voltmeter", elevation_deg=120.0, distance_m=0.01, focal_length_mm=5.0)
        self.assertTrue(p_near.clamped)
        self.assertEqual(p_near.elevation_deg, MAX_ELEVATION_DEG)
        self.assertEqual(p_near.distance_m, MIN_CLEARANCE_M)
        self.assertEqual(p_near.focal_length_mm, MIN_FOCAL_MM)

        p_far = inspect_view("lab1_electrical", [99.0, -99.0, -5.0], elevation_deg=-10.0, distance_m=99.0, focal_length_mm=200.0)
        self.assertTrue(p_far.clamped)
        self.assertEqual(p_far.elevation_deg, MIN_ELEVATION_DEG)
        self.assertEqual(p_far.distance_m, MAX_ROOM_DIST_M)
        self.assertEqual(p_far.focal_length_mm, MAX_FOCAL_MM)
        self.assertEqual(p_far.target_m[0], 1.8)
        self.assertEqual(p_far.target_m[1], -0.7)
        self.assertEqual(p_far.target_m[2], 0.04)

    def test_camera_moves_do_not_advance_f02_clock_or_acquisition_count(self) -> None:
        store = VisualEventStore()
        pixels = bytes([128] * (4 * 4 * 3))
        frame = store.record_acquisition(
            event_id="ev:001",
            timestamp_s=1.5,
            width=4,
            height=4,
            pixel_bytes=pixels,
            readings={"voltage_v": 1.42, "current_a": 0.14},
        )
        _ = inspect_station("lab1_electrical", "analog_voltmeter")
        _ = inspect_view("lab1_electrical", "analog_voltmeter", azimuth_deg=35.0, elevation_deg=15.0, distance_m=0.65)
        cap = store.capture_panel(frame.event_id)
        self.assertEqual(store.acquisition_count, 1)
        self.assertEqual(store.clock_s, 1.5)
        self.assertFalse(cap["clock_advanced"])
        self.assertEqual(cap["event_id"], "ev:001")

    def test_dispatch_supports_inspect_station_and_inspect_view(self) -> None:
        with open_task_lab("circuit", seed=0, difficulty="L1") as ep:
            cat = ep.full_lab_tool_catalog()
            self.assertIn("lab_camera_inspect_station", cat["tools"])
            self.assertIn("lab_camera_inspect_view", cat["tools"])
            before_acq = ep.kernel.acquisition_index
            r1 = ep.dispatch("lab_camera_inspect_station", kwargs={"station": "analog_voltmeter"})
            self.assertTrue(r1["success"])
            self.assertEqual(r1["station_id"], "analog_voltmeter")
            self.assertFalse(r1["clock_advanced"])
            r2 = ep.dispatch(
                "lab_camera_inspect_view",
                kwargs={"target": "oscilloscope", "azimuth_deg": -25.0, "elevation_deg": 35.0, "distance_m": 0.9},
            )
            self.assertTrue(r2["success"])
            self.assertEqual(r2["station_id"], "oscilloscope")
            self.assertEqual(ep.kernel.acquisition_index, before_acq)


if __name__ == "__main__":
    unittest.main()
