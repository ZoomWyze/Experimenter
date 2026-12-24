"""Checks on recorded evidence only. No lab or renderer is created."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tools.repository.verify_j_kernel import normalized, paired_displays


class EvidenceTests(unittest.TestCase):
    def test_cross_session_event(self):
        with self.assertRaisesRegex(ValueError, "mixed sessions"):
            normalized([dict(display=dict(episode_id=str(i), event_id=f"e{i}", channels=[]))
                        for i in range(2)])

    def test_display_pair_drift(self):
        rows = []
        for seed in range(20):
            for level in ("L1", "L2", "L3", "L4"):
                flag = level in ("L2", "L4")
                channel = dict(quantity="T", unit="K", view="probe", value=int(flag),
                               reading_id="r", status=None)
                rows.append(dict(seed=seed, level=level, wrong_review=False, trace=[["read", {}]],
                                 events=[dict(acquisition_index=0, channels=[channel])],
                                 targets=[["r", "T"]] if flag else []))
        with TemporaryDirectory() as temp:
            path = Path(temp) / "fixture.jsonl"
            def verify():
                path.write_text("\n".join(map(json.dumps, rows)), encoding="utf8")
                return paired_displays(path)
            self.assertEqual(verify()["pairs"], 40)
            channels = rows[-1]["events"][0]["channels"]
            for change in ({"view": "other"}, {"value": 0}, {"reading_id": "other"}):
                original = channels[0].copy()
                channels[0].update(change)
                with self.assertRaises(ValueError):
                    verify()
                channels[0] = original
            channels.clear()
            with self.assertRaises(ValueError):
                verify()
