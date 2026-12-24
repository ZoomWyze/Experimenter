import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

from phybench.robot_free.runner import run_episode
from phybench.studio.catalog import TASKS
from phybench.tasks.titration.model import (
    AcidComposition,
    TitrationModel,
    equivalence_volumes_ml,
    indicator_color,
    solution_ph,
)
from phybench.tasks.titration.robot_free import (
    create_lab,
    create_visual_lab,
    evaluate_episode,
    reference_solve,
)
from phybench.tasks.titration import geometry


class TitrationChemistryTests(unittest.TestCase):
    def test_strong_acid_endpoint_is_neutral_and_start_matches_dilution(self):
        acid = AcidComposition("strong_monoprotic", strong_acid_M=0.1)
        self.assertAlmostEqual(solution_ph(acid, 0.0), -np.log10(0.1 * 25.0 / 75.0), places=2)
        self.assertAlmostEqual(solution_ph(acid, 25.0), 7.0, places=2)

    def test_weak_acid_half_equivalence_is_near_pka(self):
        acid = AcidComposition("weak_monoprotic", weak_acid_M=0.1, weak_pka=4.76)
        self.assertAlmostEqual(solution_ph(acid, 12.5), 4.76, delta=0.05)
        self.assertGreater(solution_ph(acid, 25.0), 8.0)

    def test_two_proton_systems_have_two_jumps_with_distinct_spacing(self):
        diprotic = AcidComposition("diprotic", diprotic_acid_M=0.06, diprotic_pka1=2.7, diprotic_pka2=7.3)
        first, second = equivalence_volumes_ml(diprotic)
        self.assertAlmostEqual(second, 2.0 * first)
        for volume in (first, second):
            self.assertGreater(solution_ph(diprotic, volume + 0.6) - solution_ph(diprotic, volume - 0.6), 0.9)
        mixture = AcidComposition("strong_weak_mixture", strong_acid_M=0.04, weak_acid_M=0.08, weak_pka=7.0)
        first, second = equivalence_volumes_ml(mixture)
        self.assertAlmostEqual((second - first) / first, 2.0)

    def test_difficulty_controls_only_hidden_family(self):
        families = {TitrationModel(seed=seed, difficulty="L3").composition.model_family for seed in range(12)}
        self.assertEqual(families, {"weak_monoprotic", "diprotic", "strong_weak_mixture"})
        self.assertEqual(TitrationModel(seed=0, difficulty="L1").truth()["model_family"], "strong_monoprotic")
        self.assertEqual(TitrationModel(seed=0, difficulty="L2").truth()["model_family"], "strong_monoprotic")

    def test_indicator_transitions(self):
        self.assertEqual(indicator_color("phenolphthalein", 7.0)["name"], "colorless")
        self.assertEqual(indicator_color("phenolphthalein", 10.5)["name"], "magenta")
        self.assertEqual(indicator_color("methyl_orange", 2.5)["name"], "red")
        self.assertEqual(indicator_color("bromothymol_blue", 9.0)["name"], "blue")


class TitrationLabTests(unittest.TestCase):
    def test_reference_agent_passes_all_gradients_on_both_tracks(self):
        for difficulty in ("L1", "L2", "L3", "L4"):
            for factory in (create_lab, create_visual_lab):
                with self.subTest(difficulty=difficulty, track=factory.__name__), tempfile.TemporaryDirectory() as directory:
                    lab = factory(seed=5, output_dir=Path(directory), difficulty=difficulty)
                    reference_solve(lab)
                    result = evaluate_episode(lab, lab.submitted_answer)
                    self.assertTrue(result["passed"], result["reason"])
                    from phybench.tasks import get_task
                    self.assertEqual(result["version"], get_task("titration").metadata["version"])

    def test_generic_runner_accepts_titration(self):
        with tempfile.TemporaryDirectory() as directory:
            result = run_episode(task_id="titration", seed=1, output_dir=Path(directory), difficulty="L3")
        self.assertTrue(result["passed"])

    def test_public_setup_lists_the_initial_burette_readings_but_no_ph(self):
        with tempfile.TemporaryDirectory() as directory:
            setups = [
                create_lab(seed=4, output_dir=Path(directory) / level, difficulty=level).public_setup()
                for level in ("L1", "L2", "L3", "L4")
            ]
            lab = create_lab(seed=4, output_dir=Path(directory) / "run", difficulty="L2")
            prepared = lab.prepare_sample()["observation"]
        self.assertEqual(setups[0], setups[1])
        self.assertEqual(setups[0], setups[2])
        self.assertEqual(round(lab.samples[0]['initial_reading_ml'],2), prepared["burette_reading_ml"])
        self.assertFalse([key for key in setups[0] if "ph" in key.split("_")])

    def test_delivery_is_inexact_and_burette_is_bounded(self):
        with tempfile.TemporaryDirectory() as directory:
            lab = create_lab(seed=0, output_dir=Path(directory), difficulty="L1")
            prepared = lab.prepare_sample()
            initial = prepared["observation"]["burette_reading_ml"]
            added = lab.add_titrant(10.0)
            self.assertTrue(added['success'])
            self.assertGreater(added["observation"]["burette_reading_ml"], initial)
            self.assertTrue(lab.add_titrant(25.0)["success"])
            overflow = lab.add_titrant(25.0)
            self.assertFalse(overflow["success"])
            self.assertIn("50.00 mL", overflow["message"])

    def test_visual_track_hides_numeric_readings_and_requests_three_views(self):
        with tempfile.TemporaryDirectory() as directory:
            lab = create_visual_lab(seed=0, output_dir=Path(directory), difficulty="L2")
            prepared = lab.prepare_sample()
            added = lab.add_titrant(5.0)
            for result in (prepared, added):
                serialized = json.dumps(result)
                self.assertNotIn("burette_reading_ml", serialized)
                self.assertNotIn('"ph"', serialized)
                self.assertNotIn("solution_color", serialized)
            capture = lab.capture_request("add_titrant", {"volume_ml": 5.0}, added)
            self.assertEqual(capture["capture_mode"], "views")
            self.assertEqual(capture["views"], ["burette", "ph_meter", "beaker"])
            self.assertFalse(lab.read_instruments()["success"])
            fallback = lab.render_readout_capture(tag="readout")
            with Image.open(fallback["image_path"]) as image:
                self.assertEqual(image.format, "PNG")
                self.assertGreaterEqual(image.width, 1200)

    def test_studio_contract_matches_visual_lab(self):
        task = TASKS["titration"]
        names = {tool["name"] for tool in task.tools}
        self.assertEqual(names, {"help", "state_hypothesis", "prepare_sample", "add_indicator", "add_titrant", "observe", "submit", "calculate"})
        with tempfile.TemporaryDirectory() as directory:
            lab = create_visual_lab(seed=0, output_dir=Path(directory))
            for name in names:
                self.assertTrue(callable(getattr(lab, name)))
        self.assertEqual([row["id"] for row in task.difficulties], ["L1", "L2", "L3", "L4"])


def _reference(seed: int, difficulty: str, directory: str, *, before=None):
    lab = create_lab(seed=seed, output_dir=Path(directory), difficulty=difficulty)
    if before:
        before(lab)
    reference_solve(lab)
    return lab, dict(lab.submitted_answer)


class TitrationGateTests(unittest.TestCase):
    def test_optional_measurements_and_prediction_history_do_not_gate_science(self):
        from tests.unit.identification_contract_cases import contract_case
        for scenario in ('report', 'prediction', 'receipt'):
            contract_case(self, 'titration', scenario)

    def test_required_review_and_scientific_parameters(self):
        from tests.unit.identification_contract_cases import contract_case
        for scenario in ('review', 'science', 'validity'):
            contract_case(self, 'titration', scenario)

    def test_wrong_acid_family_concentration_and_endpoint_fail(self):
        from tools.evaluation.audit_identification_result_only import truth_answer
        for level in ('L1', 'L2', 'L3', 'L4'):
            with self.subTest(level=level), tempfile.TemporaryDirectory() as directory:
                lab = create_lab(seed=7, output_dir=directory, difficulty=level)
                answer = truth_answer(lab)
                self.assertTrue(evaluate_episode(lab, answer)['passed'])
                for changed in (dict(answer, model_family='invalid'),
                                dict(answer, acid_concentration_M=answer['acid_concentration_M']*1.5),
                                dict(answer, equivalence_volumes_ml=[])):
                    self.assertFalse(evaluate_episode(lab, changed)['passed'])

    def test_acquired_outlier_requires_correct_localization(self):
        import copy
        from tools.evaluation.audit_identification_result_only import truth_answer
        for level in ('L2', 'L4'):
            for factory in (create_lab, create_visual_lab):
                with self.subTest(level=level, track=factory.__name__), tempfile.TemporaryDirectory() as directory:
                    lab = factory(seed=7, output_dir=directory, difficulty=level)
                    self.assertTrue(lab.prepare_sample()['success'])
                    endpoint=lab.truth()['equivalence_volumes_ml'][0]
                    remaining=max(0.,endpoint-1.)
                    while remaining>=.1:
                        dose=min(20.,round(remaining/.05)*.05)
                        self.assertTrue(lab.add_titrant(dose)['success'])
                        remaining-=dose
                    for _ in range(8):self.assertTrue(lab.add_titrant(.2)['success'])
                    answer = truth_answer(lab)
                    self.assertTrue(answer['measurement_assessment']['anomaly_detected'])
                    self.assertTrue(evaluate_episode(lab, answer)['passed'])
                    wrong = copy.deepcopy(answer)
                    wrong['measurement_assessment'] = {'anomaly_detected': False, 'affected_readings': []}
                    self.assertIn('measurement_diagnosis', evaluate_episode(lab, wrong)['failed_gates'])

    def test_result_structure_and_strict_json(self):
        from tools.evaluation.audit_identification_result_only import truth_answer
        with tempfile.TemporaryDirectory() as directory:
            lab = create_lab(seed=1, difficulty='L3', output_dir=directory)
            result = evaluate_episode(lab, truth_answer(lab))
        self.assertTrue(result['passed'])
        self.assertEqual(result['score_components'], {})
        self.assertEqual(result['score_weights'], {})
        self.assertIsNone(result['outcome']['evidence_sufficient'])
        self.assertEqual(result['outcome']['evidence_status'], 'not_assessed')
        json.dumps(result, allow_nan=False)



# Textbook acids a blind agent might assume, one per level, so that the reading
# gates rather than the acid system are what has to stop it.
TEXTBOOK = {
    "L1": AcidComposition("strong_monoprotic", strong_acid_M=0.1000),
    "L2": AcidComposition("strong_monoprotic", strong_acid_M=0.1000),
    "L3": AcidComposition("diprotic", diprotic_acid_M=0.0675, diprotic_pka1=2.7, diprotic_pka2=7.3),
    "L4": AcidComposition("diprotic", diprotic_acid_M=0.0675, diprotic_pka1=2.7, diprotic_pka2=7.3),
}
TEXTBOOK_ANSWER = {
    "L1": (0.1000, []),
    "L2": (0.1000, []),
    "L3": (0.0675, [2.7, 7.3]),
    "L4": (0.0675, [2.7, 7.3]),
}
ANTI_GUESS_SEEDS = range(300)


def _textbook_plan(acid: AcidComposition) -> list[float]:
    """Requested volumes that close in on each textbook equivalence point and pass the last one."""

    steps, delivered = [], 0.0
    for volume in equivalence_volumes_ml(acid):
        start = round(volume - 1.0, 2)
        steps.append(round(start - delivered, 2))
        steps.extend([0.15] * 14)
        delivered = start + 14 * 0.15
    return steps + [1.0, 1.0, 1.0]


def _blind_titration(seed: int, difficulty: str, directory: str) -> dict:
    """Score a textbook guess with a correct review, independently of evidence."""
    from tests.unit.current_contract_fixtures import evaluate_fixture

    acid = TEXTBOOK[difficulty]
    lab = create_visual_lab(seed=seed, output_dir=Path(directory), difficulty=difficulty)
    lab.state_hypothesis(f"a textbook {acid.model_family} acid", "the curve follows the textbook charge balance")
    rows = []
    for sample_id in range(2):
        lab.prepare_sample()
        initial=0.0  # The blind policy does not read the meniscus.
        lab.add_indicator("phenolphthalein")
        requested = 0.0
        rows.append({"reading_id":f"invented-{sample_id}-start", "sample_id": sample_id, "burette_reading_ml": initial, "ph": round(solution_ph(acid, 0.0), 2)})
        for step in _textbook_plan(acid):
            lab.add_titrant(step)
            requested += step
            rows.append({
                "reading_id":f"invented-{sample_id}-{len(rows)}",
                "sample_id": sample_id,
                "burette_reading_ml": round(initial + requested, 2),
                "ph": round(solution_ph(acid, requested), 2),
            })
    concentration, pkas = TEXTBOOK_ANSWER[difficulty]
    answer=dict(
        model_family=acid.model_family,
        acid_concentration_M=concentration,
        pka_values=pkas,
        equivalence_volumes_ml=equivalence_volumes_ml(acid),
        recommended_indicator="phenolphthalein",
        measurements=rows,
        reasoning="never read the instruments",
    )
    return evaluate_fixture(lab, answer)


def _random_titration(seed: int, difficulty: str, directory: str) -> dict:
    from tests.unit.current_contract_fixtures import evaluate_fixture
    rng = np.random.default_rng(10_000 + seed)
    lab = create_lab(seed=seed, output_dir=Path(directory), difficulty=difficulty)
    lab.state_hypothesis("some acid", "some curve")
    for _ in range(int(rng.integers(1, 3))):
        lab.prepare_sample()
        lab.add_indicator(str(rng.choice(["phenolphthalein", "methyl_orange", "bromothymol_blue"])))
        for _ in range(int(rng.integers(2, 8))):
            lab.add_titrant(float(rng.uniform(0.05, 8.0)))
    answer=dict(
        model_family=str(rng.choice(["strong_monoprotic", "weak_monoprotic", "diprotic", "strong_weak_mixture"])),
        acid_concentration_M=float(rng.uniform(0.01, 0.3)),
        second_component_concentration_M=float(rng.uniform(0.01, 0.3)) if rng.random() < 0.5 else None,
        pka_values=[float(value) for value in rng.uniform(1.0, 12.0, size=int(rng.integers(0, 3)))],
        equivalence_volumes_ml=[float(value) for value in rng.uniform(5.0, 45.0, size=int(rng.integers(1, 3)))],
        recommended_indicator=str(rng.choice(["phenolphthalein", "methyl_orange", "bromothymol_blue"])),
        measurements=[
            {"reading_id":f"invented-{i}", "sample_id": int(rng.integers(0, 2)), "burette_reading_ml": float(rng.uniform(0, 50)), "ph": float(rng.uniform(0, 14))}
            for i in range(int(rng.integers(5, 20)))
        ],
        reasoning="random",
    )
    return evaluate_fixture(lab, answer)


def _pass_count(agent, difficulty: str) -> int:
    passed = 0
    for seed in ANTI_GUESS_SEEDS:
        with tempfile.TemporaryDirectory() as directory:
            passed += bool(agent(seed, difficulty, directory)["passed"])
    return passed


class TitrationAntiGuessingTests(unittest.TestCase):
    def test_random_submissions_never_pass(self):
        for difficulty in ("L1", "L2", "L3", "L4"):
            with self.subTest(difficulty=difficulty):
                self.assertEqual(_pass_count(_random_titration, difficulty), 0)

    def test_invented_textbook_readings_rarely_pass(self):
        for difficulty in ("L1", "L2", "L3", "L4"):
            with self.subTest(difficulty=difficulty):
                self.assertLessEqual(_pass_count(_blind_titration, difficulty), 6)


class MultiViewObservationTests(unittest.TestCase):
    def test_instrument_views_are_labelled_in_order(self):
        from phybench.agent.openai_responses import image_message

        with tempfile.TemporaryDirectory() as directory:
            frames = Path(directory) / "frames"
            frames.mkdir()
            rows = []
            for index, view in enumerate(("burette", "ph_meter", "beaker")):
                path = frames / f"readout-v{index}.png"
                Image.new("RGB", (8, 8), (255, 255, 255)).save(path)
                rows.append({"frame_index": index, "view": view, "image_path": str(path)})
            message = image_message(
                {"observation": {"camera": "readout", "capture_mode": "views", "views": ["burette", "ph_meter", "beaker"], "frames": rows}},
                allowed_root=frames,
            )
        text = json.dumps(message)
        self.assertIn("3 instrument cameras in order: burette, ph_meter, beaker", text)
        self.assertEqual(text.count("input_image"), 3)


class TitrationGeometryTests(unittest.TestCase):
    def test_lathe_and_rounded_box_face_outward(self):
        mesh = geometry.lathe([(0.01, 0.0), (0.01, 0.1)], segments=24)
        corners = mesh.points[mesh.indices[:4]]
        normal = np.cross(corners[2] - corners[0], corners[3] - corners[1])
        centre = corners.mean(axis=0)
        self.assertGreater(float(np.dot(normal, [centre[0], centre[1], 0.0])), 0.0)
        box = geometry.rounded_box((0.2, 0.1, 0.05), 0.01)
        quads = box.indices.reshape(-1, 4)
        corners = box.points[quads]
        normals = np.cross(corners[:, 2] - corners[:, 0], corners[:, 3] - corners[:, 1])
        dots = np.einsum("ij,ij->i", normals, corners.mean(axis=1))
        self.assertTrue(np.all(dots[np.linalg.norm(normals, axis=1) > 1e-12] > 0))

    def test_closed_glass_profile_keeps_base_thickness(self):
        outer = [(0.0, 0.0), (0.03, 0.0), (0.034, 0.002), (0.035, 0.004), (0.035, 0.09)]
        profile = geometry.glass_wall_profile(outer, 0.002)
        inner = profile[len(outer) + 5:]
        self.assertTrue(all(z >= 0.002 - 1e-12 for _, z in inner))


if __name__ == "__main__":
    unittest.main()
