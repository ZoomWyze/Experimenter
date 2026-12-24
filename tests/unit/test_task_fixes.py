"""Regression checks for budget, glass dispersion and tube visibility."""
import copy
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

from phybench.tasks.refraction.model import RefractionModel, RED_INDEX_RANGE
from phybench.tasks.titration import robot_free as titration


class TitrationBudgetAndEvidenceTests(unittest.TestCase):
    def test_reference_with_help_fits_budget_on_both_tracks(self):
        for factory in (titration.create_lab, titration.create_visual_lab):
            for seed in range(20):
                with self.subTest(track=factory.__name__, seed=seed), tempfile.TemporaryDirectory() as directory:
                    lab = factory(seed=seed, difficulty='L3', output_dir=directory)
                    lab.help()
                    titration.reference_solve(lab)
                    result = titration.evaluate_episode(lab, lab.submitted_answer)
                    self.assertTrue(result['passed'], result['failed_gates'])
                    self.assertLessEqual(sum(row.get('type') == 'tool_call' for row in lab.transcript), 200)
                    # L3 also validates the revised law on a fresh third aliquot.
                    self.assertEqual(len(lab.samples), 3)

    def test_three_points_and_independent_local_brackets_suffice_but_two_fail(self):
        with tempfile.TemporaryDirectory() as directory:
            lab = titration.create_lab(seed=2, difficulty='L1', output_dir=directory)
            titration.reference_solve(lab)
            target = lab.truth()['equivalence_volumes_ml'][0]
            # samples is a defensive snapshot; edit the fixture's actual history.
            scout, dense = lab._samples
            scout['readings'] = [row for row in scout['readings'] if abs(row['delivered_ml'] - target) <= 1.2]
            near = [row for row in dense['readings'] if abs(row['delivered_ml'] - target) <= 0.6]
            selected = [near[0], near[len(near)//2], near[-1]]
            dense['readings'] = selected + [row for row in dense['readings'] if row['delivered_ml'] > target + 1.5]
            answer = copy.deepcopy(lab.submitted_answer)
            answer['measurements'] = [dict(sample_id=s['sample_id'], burette_reading_ml=r['burette_reading_ml'], ph=r['ph_display'])
                                      for s in lab.samples for r in s['readings']]
            result = titration.evaluate_episode(lab, answer)
            self.assertTrue(result['passed'], result['failed_gates'])
            self.assertEqual(result['details']['evidence']['complete_titrations'], 1)
            dense['readings'].remove(selected[1])
            answer['measurements'] = [r for r in answer['measurements'] if not
                                      (r['sample_id'] == 1 and r['burette_reading_ml'] == selected[1]['burette_reading_ml'])]
            result = titration.evaluate_episode(lab, answer)
            self.assertIn('endpoints_resolved_in_replicate', result['failed_gates'])

    def test_unreported_or_one_sided_rechecks_cannot_replace_independent_evidence(self):
        for mode in ('missing', 'one_sided', 'wrong_ph', 'duplicate'):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as directory:
                lab = titration.create_lab(seed=2, difficulty='L1', output_dir=directory)
                titration.reference_solve(lab)
                answer = copy.deepcopy(lab.submitted_answer)
                initial = lab.samples[0]['initial_reading_ml']
                target = lab.truth()['equivalence_volumes_ml'][0]
                if mode == 'missing':
                    answer['measurements'] = [r for r in answer['measurements'] if r['sample_id'] != 0]
                elif mode == 'one_sided':
                    answer['measurements'] = [r for r in answer['measurements'] if r['sample_id'] != 0
                                              or r['burette_reading_ml'] - initial < target]
                elif mode == 'wrong_ph':
                    for r in answer['measurements']:
                        if r['sample_id'] == 0:
                            r['ph'] += 0.03
                else:
                    answer['measurements'] = [r for r in answer['measurements'] if r['sample_id'] != 0] * 2
                result = titration.evaluate_episode(lab, answer)
                self.assertIn('endpoints_resolved_in_replicate', result['failed_gates'])


class AbbeSamplingTests(unittest.TestCase):
    @staticmethod
    def abbe(model):
        n = lambda w: model.cauchy_a + model.cauchy_b_um2 / w**2
        return (n(0.5876) - 1) / (n(0.4861) - n(0.6563))

    def test_standard_abbe_range_and_seeded_red_index_for_all_development_seeds(self):
        values = []
        for seed in range(1000):
            model = RefractionModel(seed=seed, difficulty='L3')
            values.append(self.abbe(model))
            self.assertTrue(18 <= values[-1] <= 35)
            self.assertAlmostEqual(model.refractive_index(650), RefractionModel(seed=seed, difficulty='L1').refractive_index(650))
            self.assertGreater(model.refractive_index(450), model.refractive_index(532))
            self.assertGreater(model.refractive_index(532), model.refractive_index(650))
        self.assertLess(min(values), 18.2)
        self.assertGreater(max(values), 34.8)

    def test_extreme_red_indices_and_abbe_numbers_obey_the_definition(self):
        for red in RED_INDEX_RANGE:
            for abbe in (18, 35):
                rng = unittest.mock.Mock()
                rng.uniform.side_effect = [red, abbe]
                with patch('phybench.tasks.refraction.model.np.random.default_rng', return_value=rng):
                    model = RefractionModel(seed=0, difficulty='L3')
                self.assertAlmostEqual(model.refractive_index(650), red)
                self.assertAlmostEqual(self.abbe(model), abbe)
                self.assertGreater(model.cauchy_b_um2, 0)




if __name__ == '__main__':
    unittest.main()
