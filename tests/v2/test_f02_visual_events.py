"""Unit tests for F02 visual event contract invariants."""

from __future__ import annotations

import hashlib
import unittest

from phybench_v2.core.visual_events import VisualEventStore


class TestF02VisualEvents(unittest.TestCase):
    def test_capture_panel_shares_event_without_advancing_clock_or_acq(self) -> None:
        store = VisualEventStore()
        f0 = store.record_acquisition(
            event_id="e0", timestamp_s=1.0, width=100, height=80,
            pixel_bytes=b"\x00" * 8000, readings={"voltage_v": 1.42},
        )
        panel = store.capture_panel("e0")
        self.assertEqual(panel["frame_id"], f0.frame_id)
        self.assertTrue(panel["shared_event"])
        self.assertFalse(panel["clock_advanced"])
        self.assertEqual(store.acquisition_count, 1)
        self.assertEqual(store.clock_s, 1.0)

    def test_crop_history_preserves_lineage_and_rejects_injected_readings(self) -> None:
        store = VisualEventStore()
        f0 = store.record_acquisition(
            event_id="e0", timestamp_s=1.0, width=100, height=80,
            pixel_bytes=b"\x00" * 8000, readings={"voltage_v": 1.42},
        )
        with self.assertRaises(ValueError):
            store.crop_history(f0.frame_id, (0, 0, 50, 40), injected_readings={"voltage_v": 9.99})
        with self.assertRaises(ValueError):
            store.crop_history(f0.frame_id, (0, 0, 200, 40))
        crop = store.crop_history(f0.frame_id, (10, 10, 60, 50))
        self.assertEqual(crop.source_frame_id, f0.frame_id)
        self.assertFalse(hasattr(crop, "readings"))
        self.assertFalse(crop.is_live)

    def test_replay_view_fails_closed_when_snapshot_missing(self) -> None:
        store = VisualEventStore()
        with self.assertRaises(KeyError):
            store.replay_view("missing-event")
        f0 = store.record_acquisition(
            event_id="e0", timestamp_s=1.0, width=100, height=80,
            pixel_bytes=b"\x00" * 8000, readings={"voltage_v": 1.42},
        )
        store.inspect_live(
            event_id="e1-live", timestamp_s=5.0, width=100, height=80,
            pixel_bytes=b"\xff" * 8000, readings={"voltage_v": 1.20},
        )
        rep = store.replay_view("e0")
        self.assertEqual(rep["frame_id"], f0.frame_id)
        self.assertNotIn("readings", rep)
        self.assertEqual(store.host_readings("e0"), {"voltage_v": 1.42})
        self.assertEqual(store.frame_pixels(rep["frame_id"]), bytes(8000))
        self.assertFalse(rep["is_live"])

    def test_inspect_live_creates_fresh_event_never_marked_historical(self) -> None:
        store = VisualEventStore()
        live = store.inspect_live(
            event_id="live-1", timestamp_s=2.5, width=64, height=64,
            pixel_bytes=b"\x80" * 4096, readings={"current_a": 0.25},
        )
        self.assertTrue(live["is_live"])
        self.assertFalse(live["is_historical_replay"])
        self.assertEqual(store.acquisition_count, 1)
        self.assertEqual(store.clock_s, 2.5)

    def test_packed_crop_is_exact_and_scoped(self) -> None:
        for channels in (1, 3, 4):
            original = bytes(range(12 * channels))
            data = bytearray(original)
            readings = {"meter": [42]}
            store = VisualEventStore()
            other = VisualEventStore()
            for owner in (store, other):
                raw = owner.record_acquisition(event_id="e", timestamp_s=2, width=4, height=3,
                                               pixel_bytes=data, readings=readings)
            with self.assertRaises(KeyError):
                store.frame_pixels(raw.frame_id)
            data[0] = 255
            readings["meter"][0] = 0
            store.host_readings("e")["meter"].clear()
            self.assertEqual(store.host_readings("e"), {"meter": [42]})
            fid = store.capture_panel("e")["frame_id"]
            self.assertEqual(store.frame_pixels(fid), original)
            box = [1, 1, 3, 3]
            crop = store.crop_history(fid, box)
            box[0] = 0
            self.assertEqual(crop.crop_box, (1, 1, 3, 3))
            expected = original[5*channels:7*channels] + original[9*channels:11*channels]
            self.assertEqual(store.frame_pixels(crop.frame_id), expected)
            self.assertEqual(crop.pixel_sha256, hashlib.sha256(expected).hexdigest())
            nested = store.crop_history(crop.frame_id, (1, 0, 2, 2))
            self.assertEqual(store.frame_pixels(nested.frame_id), expected[channels:2*channels] + expected[3*channels:])
            self.assertEqual((store.clock_s, store.acquisition_count), (2, 1))
            for bad in ((0.5, 0, 1, 1), (False, 0, 1, 1), (0, 0, 0, 1)):
                with self.assertRaises(ValueError):
                    store.crop_history(fid, bad)

    def test_failed_acquisition_is_atomic(self) -> None:
        store = VisualEventStore()
        valid = dict(event_id="e", timestamp_s=1, width=2, height=1, pixel_bytes=b"ab", readings={})
        for bad in (dict(timestamp_s=float("nan")), dict(timestamp_s=float("inf")), dict(timestamp_s=-1),
                    dict(readings={"x": float("nan")}), dict(pixel_bytes=b"abc"), dict(width=True),
                    dict(event_id=" "), dict(is_live="false"), dict(height=0)):
            with self.assertRaises(ValueError):
                store.record_acquisition(**(valid | bad))
            self.assertEqual((store.clock_s, store.acquisition_count), (0, 0))
        raw = store.record_acquisition(**valid)
        with self.assertRaises(ValueError):
            store.inspect_live(**valid)
        self.assertEqual((raw.acquisition_index, store.acquisition_count), (0, 1))
        del store._pixels[raw.frame_id]
        with self.assertRaises(KeyError):
            store.replay_view("e")


if __name__ == "__main__":
    unittest.main()
