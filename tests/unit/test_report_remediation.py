from tests.unit.outcome_cases import assert_outcome_case
"""Environment regressions; scientific tolerances and model mistakes stay intact."""
import itertools
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from phybench.core import scoring


class ReadingAssignmentTests(unittest.TestCase):
    def test_small_assignment_matches_exhaustive_oracle(self):
        import random
        rng = random.Random(20261027)
        for _ in range(100):
            shown = [rng.randrange(-5, 6) / 10 for _ in range(4)]
            reports = [rng.randrange(-5, 6) / 10 for _ in range(4)]
            expected = max(sum(abs(reports[r] - shown[d]) < .251 for r, d in enumerate(p))
                           for p in itertools.permutations(range(4)))
            match = scoring.match_readings([{'v': v} for v in reports],
                                           [{'v': v} for v in shown], {'v': .25})
            self.assertEqual(len(match.within), expected)

    def test_feasible_readings_do_not_fail_due_to_greedy_assignment(self):
        # The first report fits either acquisition; the second fits only zero.
        for reported in itertools.permutations([{'v': .04}, {'v': -.04}]):
            for displayed in itertools.permutations([{'v': 0.}, {'v': .08}]):
                match = scoring.match_readings(reported, displayed, {'v': .05})
                self.assertEqual(len(match.within), 2)
                self.assertEqual(len({p['displayed_index'] for p in match.pairs}), 2)

    def test_outside_tolerance_cannot_displace_a_valid_multifield_pair(self):
        match = scoring.match_readings(
            [{'v': 0., 'i': 0.}],
            [{'v': .051, 'i': 0.}, {'v': .04, 'i': .04}],
            {'v': .05, 'i': .05})
        self.assertEqual(match.within[0]['displayed_index'], 1)

    def test_decimal_boundary_and_real_error_are_distinct(self):
        self.assertEqual(len(scoring.match_readings([{'v': 1.05}], [{'v': 1.0}], {'v': .05}).within), 1)
        self.assertEqual(len(scoring.match_readings([{'v': 1.050000001}], [{'v': 1.0}], {'v': .05}).within), 0)

    def test_wrong_identity_duplicate_and_malformed_evidence_still_fail(self):
        match = scoring.match_readings(
            [{'id': 'a', 'v': 1.}, {'id': 'a', 'v': 1.}, {'id': 'b', 'v': 1.}, {}],
            [{'id': 'a', 'v': 1.}], {'v': .005}, exact=('id',))
        self.assertEqual(len(match.within), 1)
        self.assertEqual(match.fraction_within, .25)
        self.assertFalse(scoring.reading_gate(match, covered=True, coverage='test')['passed'])


class InstrumentContractTests(unittest.TestCase):
    def test_collision_accepts_exact_speed_boundary_but_rejects_excess(self):
        from phybench.tasks.collision_1d.robot_free import create_lab
        with tempfile.TemporaryDirectory() as directory:
            lab = create_lab(seed=17, output_dir=directory)
            lab.calibrate_mass(200)
            lab.calibrate_mass(500)
            for a, b, accepted in ((.8, -.4, True), (.7, -.5, True), (.3, .05, True),
                                   (.8, -.400000001, False), (.3, .050000001, False)):
                result = lab.configure_collision(mass_a_g=200, mass_b_g=500,
                                                velocity_a_m_s=a, velocity_b_m_s=b)
                self.assertEqual(result['success'], accepted, (a, b, result))

    def test_photogate_panel_uses_acquired_spacing_and_six_decimals(self):
        from PIL import ImageDraw
        from phybench.tasks.collision_1d.instrument_panel import render_instrument
        row = {'trial_id': 2, 'gate_spacing_m': .125, 'events': [
            {'event_id': 't2-a-pre', 'vehicle_id': 'A', 'phase': 'pre', 'beam_times_s': [-.123456, .012345]},
            {'event_id': 't2-b-post', 'vehicle_id': 'B', 'phase': 'post', 'beam_times_s': []}]}
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(ImageDraw.ImageDraw, 'text', autospec=True) as draw:
                render_instrument(Path(directory) / 'panel.png', 'photogates', row)
            labels = [call.args[2] for call in draw.call_args_list]
        self.assertTrue(any('beam spacing 0.125 m' in text for text in labels))
        self.assertIn('-0.123456', labels)
        self.assertIn('+0.012345', labels)
        self.assertIn('No complete crossing', labels)
        positions = {call.args[2]: call.args[1] for call in draw.call_args_list}
        self.assertEqual(positions['Beam 1'][0], positions['-0.123456'][0])
        self.assertEqual(positions['Beam 2'][0], positions['+0.012345'][0])

    def test_buffer_instrument_contract_is_level_blind_and_reporting_optional(self):
        from phybench.tasks.buffer_prep.robot_free import create_lab,create_visual_lab
        from phybench.studio.catalog import TASKS
        STUDIO = TASKS['buffer_prep']
        observed=[]
        with tempfile.TemporaryDirectory() as directory:
            for factory in (create_lab,create_visual_lab):
                for level in ('L1','L2','L3'):
                    lab=factory(seed=17,output_dir=directory,difficulty=level)
                    observed.append(lab.help()['observation']['ph_instrument'])
        self.assertTrue(all(row==observed[0] for row in observed))
        submit = next(tool for tool in STUDIO.tools if tool['name'] == 'submit')
        self.assertNotIn('measurements', submit['parameters']['required'])
        self.assertIn('observation_review', submit['parameters']['required'])
        assert_outcome_case(self,'buffer_prep','no_report')


if __name__ == '__main__':
    unittest.main()
