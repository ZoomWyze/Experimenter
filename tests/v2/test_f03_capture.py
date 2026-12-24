"""F03 offline camera and evidence rejection tests. No renderer needed."""
import tempfile
import unittest
from pathlib import Path

from tools.repository.f03_capture import JOBS, LEVELS, check_receipt, panel_plan, validate_response, verify_batch, worker


class TestCapture(unittest.TestCase):
    def test_active_panel_plan_keeps_original_plan(self):
        extra = panel_plan()
        self.assertEqual(len(extra), 6)
        self.assertEqual(len(JOBS["circuit"][1]), 1)
        self.assertEqual(len(extra["circuit"][1]), 3)
        self.assertEqual({worker(t, l) for t in extra for l in LEVELS},
                         {worker(t, l) for t in JOBS for l in LEVELS})

    def test_private_display_never_substitutes_for_visual_receipt(self):
        row = dict(reading_id="a", event_id="e", instrument="ocv_v", unit="V")
        step = dict(display=dict(displayed=[dict(row, value=3.7)]),
                    visual_receipt=dict(success=True, observation=dict(event_id="e", readings=[row])))
        check_receipt("battery_polarization_diagnosis", step)
        for bad in (dict(value=3.7), dict(event_id="wrong"), dict(unit="mV")):
            step["visual_receipt"]["observation"]["readings"] = [row | bad]
            with self.assertRaises(ValueError):
                check_receipt("battery_polarization_diagnosis", step)

    def test_all_workers_and_levels(self):
        totals = {}
        for task in JOBS:
            for level in LEVELS:
                name = worker(task, level)
                totals[name] = totals.get(name, 0) + 1
        self.assertEqual(totals, {f"{group}-{i}": n for group in ("gpt", "micius")
                                  for i, n in enumerate((6, 8, 4), start=1)})

    def test_empty_batch_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                verify_batch(Path(tmp))

    def test_camera_order_and_source(self):
        request = dict(view="meters", capture_mode="views", views=["voltmeter", "ammeter"])
        frames = [dict(frame_index=i, view=v, mime_type="image/png") for i, v in enumerate(request["views"])]
        obs = dict(view="meters", source="isaac_viewport_rgb_views", capture_mode="views", frames=frames,
                   frame_count=2, visual_reading_only=True)
        self.assertEqual(validate_response(obs, request), frames)
        for wrong in (dict(source="isaac_viewport_rgb"), dict(frames=frames[::-1]),
                      dict(frames=frames[:1]), dict(visual_reading_only=False), dict(view="overview")):
            with self.assertRaises(ValueError):
                validate_response(obs | wrong, request)

    def test_single_frame_uses_observation_view(self):
        frames = [dict(frame_index=0, mime_type="image/png")]
        obs = dict(view="scope", source="isaac_viewport_rgb", capture_mode="single", frames=frames,
                   frame_count=1, visual_reading_only=True)
        self.assertEqual(validate_response(obs, dict(view="scope")), frames)
        with self.assertRaises(ValueError):
            validate_response(obs, dict(view="overview"))


if __name__ == "__main__":
    unittest.main()
