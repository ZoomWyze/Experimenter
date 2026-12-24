"""Private archive consistency tests. No live service or capture required."""
import unittest

from tools.repository.f03_capture import TRACE_TASK, check_page_change
from tools.repository.verify_f03_readings import readings, verify_row


class TestReadingReview(unittest.TestCase):
    def setUp(self):
        self.case = dict(task="battery_polarization_diagnosis", level="L1", session="s1")
        self.step = dict(after="d1", frames=[dict(view="meter", sha256="frame1")])
        self.row = dict(self.case, display="d1", image="frame1", view="meter", field="ocv_v",
                        pixel=1.2, host=1.2, passed=True)

    def check(self, row, pixel=1.2):
        verify_row(row, self.case, self.step, "meter", "ocv_v", pixel, 1.2)

    def test_reject_foreign_evidence(self):
        self.check(self.row)
        for field in ("image", "display", "view", "session", "field", "task", "level"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.check(self.row | {field: "foreign"})

    def test_reject_false_positive_even_when_transcription_agrees(self):
        with self.assertRaises(ValueError):
            self.check(self.row | dict(pixel=1.3), 1.3)

    def test_page_change_preserves_event(self):
        state = dict(display_page=0, displayed=list(range(74)), events=["original"])
        after = state | dict(display_page=1)
        check_page_change(state, after, 1)
        for bad in (dict(events=["new"]), dict(display_page=2), dict(displayed=list(reversed(range(74))))):
            with self.assertRaises(ValueError):
                check_page_change(state, after | bad, 1)

    def test_reject_wrong_page_or_event(self):
        record = dict(instrument="field", point=0, event_id="old", value=0)
        display = dict(displayed=[record], events=[dict(event_id="new")])
        for page in (0, 1):
            step = dict(name="ramp_field", display=display | dict(display_page=page))
            case = dict(task=TRACE_TASK, level="L1", steps=[step])
            with self.assertRaises(ValueError):
                next(readings(case, {"H": [[0] * 18]}, False))
