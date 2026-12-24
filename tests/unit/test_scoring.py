import math
import tempfile
import unittest

from phybench.core import scoring
from phybench.tasks.circuit.robot_free import create_lab


def _gates(order):
    return [
        scoring.gate("r", "reading", True, "reading"),
        scoring.gate("e", "evidence", True, "evidence"),
        order,
        scoring.gate("o", "outcome", True, "outcome"),
    ]


class GradedTests(unittest.TestCase):
    def test_edges(self):
        self.assertEqual(scoring.graded(0.5, (1.0, 2.0)), 1.0)
        self.assertEqual(scoring.graded(1.5, (1.0, 2.0)), 0.5)
        self.assertEqual(scoring.graded(1.5, (1.0, 1.0)), 0.0)
        self.assertEqual(scoring.graded(math.nan, (1.0, 2.0)), 0.0)
        self.assertEqual(scoring.efficiency(10, 0), 0.0)
        self.assertEqual(scoring.efficiency(15, 10), 1.0)


class MatchReadingsTests(unittest.TestCase):
    def test_each_displayed_reading_justifies_one_report(self):
        displayed = [{"v": 1.00}, {"v": 2.00}]
        match = scoring.match_readings([{"v": 1.0}] * 5, displayed, {"v": 0.05})
        self.assertEqual(len(match.within), 1)
        self.assertEqual(match.unpaired_rows, 3)  # one more pairs with 2.00, outside the gate
        self.assertAlmostEqual(match.fraction_within, 0.2)

    def test_non_finite_displayed_rows_are_skipped_and_malformed_reports_count(self):
        displayed = [{"v": math.nan}, {"v": 1.05}]
        match = scoring.match_readings([{"v": 1.0}, {"v": "x"}, "junk"], displayed, {"v": 0.1})
        self.assertEqual(match.pairs[0]["displayed_index"], 1)
        self.assertEqual(match.malformed_rows, 2)
        self.assertAlmostEqual(match.fraction_within, 1 / 3)

    def test_exact_fields_must_agree(self):
        displayed = [{"wavelength_nm": 450, "angle": 10.0}, {"wavelength_nm": 650, "angle": 10.4}]
        reported = [{"wavelength_nm": 650, "angle": 10.0}]
        match = scoring.match_readings(reported, displayed, {"angle": 0.5}, exact=("wavelength_nm",))
        self.assertEqual(match.pairs[0]["displayed_index"], 1)

    def test_gates_must_be_positive(self):
        with self.assertRaises(ValueError):
            scoring.match_readings([], [], {"v": 0.0})


class OrderGateTests(unittest.TestCase):
    def test_only_successful_calls_count(self):
        with tempfile.TemporaryDirectory() as directory:
            lab = create_lab(seed=0, output_dir=directory)
            lab.help()
            lab.set_rheostat(500.0)  # rejected: out of range, nothing changed
            lab.state_hypothesis("")  # rejected: empty
            lab.state_hypothesis("V = E - I r")
            lab.close_switch()
            self.assertTrue(scoring.order_gate(lab)["passed"])

    def test_an_action_before_the_hypothesis_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            lab = create_lab(seed=0, output_dir=directory)
            lab.read_meters()  # looking is allowed before the hypothesis
            lab.set_rheostat(5.0)
            lab.state_hypothesis("V = E - I r")
            gate = scoring.order_gate(lab)
            self.assertFalse(gate["passed"])
            self.assertEqual(gate["detail"]["first_call"], "set_rheostat")


class FinalizeTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.lab = create_lab(seed=0, output_dir=directory.name)
        self.lab.state_hypothesis("h")
        self.order = scoring.order_gate(self.lab)

    def finalize(self, components, weights, gates=None):
        return scoring.finalize(
            components=components, weights=weights, gates=gates or _gates(self.order),
            truth={}, difficulty="L1", version="1.0",
            lab=self.lab,
        )

    def test_rejects_bad_components_and_weights(self):
        for components, weights in (
            ({"conclusion": 2.8}, {"conclusion": 1.0}),
            ({"conclusion": math.nan}, {"conclusion": 1.0}),
            ({"made_up": 1.0}, {"made_up": 1.0}),
            ({"conclusion": 1.0, "process": 1.0}, {"conclusion": 1.2, "process": -0.2}),
        ):
            with self.subTest(components=components), self.assertRaises(ValueError):
                self.finalize(components, weights)

    def test_requires_the_shared_order_gate_and_unique_ids(self):
        with self.assertRaises(ValueError):
            own_order = scoring.gate("mine", "order", True, "x")
            gates = _gates(self.order)
            self.finalize({"conclusion": 1.0}, {"conclusion": 1.0}, [*gates[:2], own_order, gates[3]])
        with self.assertRaises(ValueError):
            extra_order = scoring.gate("hypothesis_before_mixing", "order", True, "x")
            self.finalize({"conclusion": 1.0}, {"conclusion": 1.0}, [*_gates(self.order), extra_order])
        with self.assertRaises(ValueError):
            duplicate = scoring.gate("r", "repeat", True, "x")
            self.finalize({"conclusion": 1.0}, {"conclusion": 1.0}, [*_gates(self.order), duplicate])

    def test_pass_needs_all_gates_and_the_threshold(self):
        self.assertTrue(self.finalize({"conclusion": 0.7}, {"conclusion": 1.0})["passed"])
        self.assertFalse(self.finalize({"conclusion": 0.69}, {"conclusion": 1.0})["passed"])
        failing = [*_gates(self.order)[:3], scoring.gate("o", "outcome", False, "outcome")]
        result = self.finalize({"conclusion": 1.0}, {"conclusion": 1.0}, failing)
        self.assertEqual(result["failed_gates"], ["o"])
        self.assertFalse(result["passed"])
        self.assertEqual(result["score"], 1.0)

    def test_task_weights_and_partial_scores_are_preserved(self):
        components = {"reading_accuracy": .5, "evidence_design": 1., "parameter_accuracy": .8}
        weights = {"reading_accuracy": .25, "evidence_design": .25, "parameter_accuracy": .50}
        failing = [*_gates(self.order)[:3], scoring.gate("o", "outcome", False, "outcome")]
        result = self.finalize(components, weights, failing)
        self.assertEqual(result["score_weights"], weights)
        self.assertEqual(result["score_components"], components)
        self.assertEqual(result["score"], .775)
        self.assertFalse(result["passed"])
        self.assertEqual(result["failed_gates"], ["o"])

    def test_display_rounding_does_not_make_a_score_pass(self):
        result = self.finalize({"conclusion": .69996}, {"conclusion": 1.})
        self.assertEqual(result["score"], .7)
        self.assertFalse(result["passed"])

    def test_invalid_still_reports_the_order_gate(self):
        result = scoring.invalid("nothing", lab=self.lab, truth={}, difficulty="L1", version="1.0")
        ids = [row["id"] for row in result["hard_gates"]]
        self.assertEqual(ids, ["answer_submitted", scoring.ORDER_GATE_ID])

    def test_finalize_uniformly_derives_episode_counts(self):
        self.lab.set_rheostat(5.0)
        self.lab.state_hypothesis("second")
        result = self.finalize({"conclusion": 1.0}, {"conclusion": 1.0})
        self.assertEqual(result["details"]["tool_call_count"], 3)
        self.assertEqual(result["details"]["hypothesis_count"], 2)


if __name__ == "__main__":
    unittest.main()
