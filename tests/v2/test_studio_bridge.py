"""Unit tests for SharedLabStudioBridge (bare UsdGeom.Camera live WebRTC command bridge)."""

from __future__ import annotations

import math
import unittest

from phybench_v2.labs.shared_scene import SHARED_LAB_SCENES
from phybench_v2.labs.studio_bridge import SharedLabStudioBridge, look_at_row_matrix


class TestStudioBridge(unittest.TestCase):
    def test_row_matrix_is_orthonormal_and_tracks_eye(self) -> None:
        eye = (0.5, -1.2, 0.8)
        tgt = (0.2, 0.3, 0.1)
        m = look_at_row_matrix(eye, tgt)
        self.assertEqual(len(m), 16)
        # Eye translation in row 3
        self.assertAlmostEqual(m[12], eye[0], places=6)
        self.assertAlmostEqual(m[13], eye[1], places=6)
        self.assertAlmostEqual(m[14], eye[2], places=6)
        # Unit basis vectors
        for r in range(3):
            norm = math.sqrt(m[r * 4] ** 2 + m[r * 4 + 1] ** 2 + m[r * 4 + 2] ** 2)
            self.assertAlmostEqual(norm, 1.0, places=6)
        # Degenerate vertical look does not raise
        m_vert = look_at_row_matrix((0.0, 0.0, 2.0), (0.0, 0.0, 0.0))
        self.assertEqual(len(m_vert), 16)

    def test_all_6_labs_generate_live_camera_commands(self) -> None:
        for lab_id, scene in SHARED_LAB_SCENES.items():
            bridge = SharedLabStudioBridge(lab_id)
            bridge.bind_event(f"ev:{lab_id}:0")
            c_ov = bridge.overview_command()
            self.assertEqual(c_ov.action, "overview")
            self.assertFalse(c_ov.clock_advanced)
            first_station = scene.stations[0].instrument_id
            c_st = bridge.station_command(first_station)
            self.assertEqual(c_st.action, "inspect_station")
            self.assertFalse(c_st.clock_advanced)
            c_vw = bridge.view_command(first_station, azimuth_deg=35.0, elevation_deg=28.0, distance_m=0.9)
            self.assertEqual(c_vw.action, "inspect_view")
            self.assertTrue(c_vw.shared_event)
            self.assertEqual(len(bridge.history), 3)
            self.assertEqual(bridge.history[-1]["event_id"], f"ev:{lab_id}:0")


if __name__ == "__main__":
    unittest.main()
