"""Visual review aliases resolve only to the same returned instrument reading."""
import copy
import tempfile
import unittest
import importlib
from pathlib import Path

from phybench.core.measurement_diagnosis import correct, targets


class ReviewAliasRepairTests(unittest.TestCase):
    def test_extraction_display_name_maps_to_the_same_component_reading(self):
        from phybench.tasks.acid_base_liquid_liquid_extraction import robot_free
        for level in ("L2", "L4"):
            for factory in (robot_free.create_lab, robot_free.create_visual_lab):
                with self.subTest(level=level, track=factory.__name__), tempfile.TemporaryDirectory() as folder:
                    lab = factory(seed=107, difficulty=level, output_dir=folder)
                    robot_free.reference_solve(lab)
                    selected = targets(lab)[0]
                    row = next(r for r in lab._displayed
                               if r["reading_id"] == selected["observation"]["reading_id"])
                    answer = {"measurement_assessment": {
                        "anomaly_detected": True,
                        "affected_readings": [{
                            "quantity": f"{row['phase']} A mass",
                            "observation": selected["observation"],
                        }],
                    }}
                    self.assertTrue(correct(lab, answer))
                    answer["measurement_assessment"]["affected_readings"][0]["quantity"] = "organic A mass"
                    self.assertFalse(correct(lab, answer))

    def _review_with_public_context(self, task, level, operation=None):
        api = importlib.import_module(f"phybench.tasks.{task}.robot_free")
        with tempfile.TemporaryDirectory() as folder:
            lab = api.create_lab(seed=107, difficulty=level, output_dir=folder)
            api.reference_solve(lab)
            expected = targets(lab)
            self.assertTrue(expected, (task, level))
            selected = expected[0]
            row = next(
                record for record in lab._displayed
                if record["reading_id"] == selected["observation"]["reading_id"]
            )
            observation = {"reading_id": row["reading_id"]}
            for key, (column,) in lab.review_observation_fields.items():
                if column in row:
                    observation[key] = row[column]
            item = dict(selected, observation=observation)
            answer = {"measurement_assessment": {
                "anomaly_detected": True, "affected_readings": [item, *expected[1:]]}}
            self.assertTrue(correct(lab, answer), (task, level, item))
            for key in observation.keys() - {"reading_id"}:
                changed = copy.deepcopy(answer)
                changed["measurement_assessment"]["affected_readings"][0]["observation"][key] = "invalid"
                self.assertFalse(correct(lab, changed), (task, level, key))
            self.assertFalse(correct(lab, {
                "measurement_assessment": {
                    "anomaly_detected": True,
                    "affected_readings": [item, *expected[1:], copy.deepcopy(item)],
                },
            }))

    def test_event_context_aliases_across_both_levels(self):
        for task in (
            "photoelectric_effect_identification",
            "enzyme_inhibition_identification",
            "damped_oscillator_identification",
        ):
            for level in ("L2", "L4"):
                with self.subTest(task=task, level=level):
                    self._review_with_public_context(task, level)

    def test_competitive_adsorption_event_id_alias(self):
        from phybench.tasks.competitive_adsorption_identification.robot_free import create_lab
        for level in ("L2", "L4"):
            from phybench.tasks.competitive_adsorption_identification.robot_free import create_visual_lab
            for factory in (create_lab, create_visual_lab):
                with self.subTest(level=level, track=factory.__name__), tempfile.TemporaryDirectory() as folder:
                    lab = factory(seed=107, difficulty=level, output_dir=folder)
                    lab.replace_cartridge()
                    for _ in range(4):
                        lab.acquire(10)
                    selected = targets(lab)[0]
                    row = next(
                        item for item in lab._displayed
                        if item["reading_id"] == selected["observation"]["reading_id"]
                    )
                    item = {
                        **selected,
                        "observation": {
                            "reading_id": row["reading_id"],
                            "event_id": row["event"],
                        },
                    }
                    answer = {"measurement_assessment": {
                        "anomaly_detected": True, "affected_readings": [item]}}
                    self.assertTrue(correct(lab, answer))
                    wrong = copy.deepcopy(answer)
                    wrong["measurement_assessment"]["affected_readings"][0]["observation"]["event_id"] = 99
                    self.assertFalse(correct(lab, wrong))

    def test_buffer_evidence_id_alias_maps_to_public_reading_coordinates(self):
        from phybench.tasks.buffer_prep.robot_free import create_visual_lab

        for level in ("L2", "L4"):
            with self.subTest(level=level), tempfile.TemporaryDirectory() as folder:
                lab = create_visual_lab(seed=107, difficulty=level, output_dir=folder)
                lab.prepare_beaker()
                receipt = None
                for _ in range(24):
                    result = lab.add_titrant(.05)
                    if not result["success"]:
                        continue
                    receipt = result["observation"]
                    if lab._model.disturbance_events:
                        break
                self.assertIsNotNone(receipt)
                self.assertIn("sample_id", receipt)
                self.assertIn("reading_index", receipt)
                self.assertIn("evidence_id", receipt)
                row = lab._current()["readings"][-1]
                lab.on_capture_succeeded("observe", {}, {"frames": [
                    {"image_path": "ph-meter-frame.png", "view": "ph_meter"},
                    {"image_path": "beaker-frame.png", "view": "beaker"},
                ]})
                lab.on_model_images_selected("observe", {}, [
                    {"image_path": str(Path("ph-meter-frame.png").resolve())},
                    {"image_path": str(Path("beaker-frame.png").resolve())},
                ])
                lab.on_model_frame_records(["frame-000045", "frame-000046"])
                item = {"quantity": "pH", "observation": {
                    "evidence_id": receipt["evidence_id"],
                    "displayed_value": row["ph_display"],
                    "frame_id": "frame-000045",
                }}
                self.assertTrue(correct(lab, {"measurement_assessment": {
                    "anomaly_detected": True, "affected_readings": [item]}}))
                for field, value in (("evidence_id", "b99:999"),
                                     ("displayed_value", row["ph_display"] + 1),
                                     ("frame_id", "invented-frame")):
                    changed = copy.deepcopy(item)
                    changed["observation"][field] = value
                    self.assertFalse(correct(lab, {"measurement_assessment": {
                        "anomaly_detected": True, "affected_readings": [changed]}}))
                wrong_frame = copy.deepcopy(item)
                wrong_frame["observation"]["frame_id"] = "frame-000046"
                self.assertFalse(correct(lab, {"measurement_assessment": {
                    "anomaly_detected": True, "affected_readings": [wrong_frame]}}))


if __name__ == "__main__":
    unittest.main()
