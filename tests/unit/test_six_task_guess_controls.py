"""Full-protocol fabricated reports for diffraction and adsorption.

These controls perform the ordinary acquisition sequence, then compare a blind
parameter guess with a self-consistent synthetic report. Synthetic values never
replace the instrument records held by the lab. The optional ``fabricated=False``
mode is an extra diagnostic using genuine evidence; a lucky parameter guess can
legitimately meet the scientific limits and is not a fabricated-report control.
"""
import tempfile
import unittest
from unittest.mock import patch

import numpy as np


def powder_attempt(seed, level, fabricated):
    from phybench.tasks.powder_lattice_identification import robot_free, reference
    from phybench.tasks.powder_lattice_identification.model import spectrum

    rng = np.random.default_rng(seed + 97001)
    a = .405 if fabricated else float(rng.uniform(.38, .43))
    centering = 'P' if fabricated else ('P', 'I')[int(rng.integers(2))]
    candidate = (a, a, centering, 'cubic')
    with tempfile.TemporaryDirectory() as directory:
        lab = robot_free.create_lab(seed=seed, difficulty=level, output_dir=directory)
        if fabricated:
            commit = lab.commit_prediction

            def commit_textbook(**kwargs):
                kwargs['zero_deg'] = 0.
                kwargs['predictions'] = spectrum(a, a, centering, .13, 18, 48, .06, 0.)[:2].tolist()
                return commit(**kwargs)

            lab.commit_prediction = commit_textbook
        with patch.object(reference, 'identify', return_value=candidate):
            reference.solve(lab)
        answer = lab.submitted_answer
        if fabricated:
            values = {}
            for event in lab.events:
                if event['sample'] == 'standard':
                    synthetic = [x for x in (28.44, 47.30, 56.12)
                                 if event['start'] <= x <= event['stop']]
                else:
                    synthetic = spectrum(a, a, centering, event['wavelength'],
                                         event['start'], event['stop'],
                                         .06 if event['mode'] == 'fine' else .35, 0.)
                for index, reading_id in enumerate(event['ids']):
                    values[reading_id] = round(float(synthetic[index]), 2) if index < len(synthetic) else 0.
            answer['measurements'] = [dict(row, value=values[row['reading_id']]) for row in answer['measurements']]
        return robot_free.evaluate_episode(lab, answer)['passed']


def adsorption_attempt(seed, level, fabricated):
    from phybench.tasks.competitive_adsorption_identification import robot_free, reference
    from phybench.tasks.competitive_adsorption_identification.model import advance

    rng = np.random.default_rng(seed + 98001)
    candidate = ((.8, 2.25, 5.5, .85, 0., 0.) if fabricated else
                 (float(rng.uniform(.65, .95)), float(rng.uniform(1.5, 3.)),
                  float(rng.uniform(4., 7.)), float(rng.uniform(.6, 1.1)), 0., 0.))
    with tempfile.TemporaryDirectory() as directory:
        lab = robot_free.create_lab(seed=seed, difficulty=level, output_dir=directory)
        with patch.object(reference, 'identify', return_value=candidate):
            reference.solve(lab)
        answer = lab.submitted_answer
        if fabricated:
            values = {}
            state = np.zeros((3, 3, 2))
            previous = None
            for event in lab.events:
                if event['cartridge'] != previous:
                    state = np.zeros((3, 3, 2))
                _, synthetic, state = advance(candidate, state, **event['condition'])
                for reading_id, value in zip(event['ids'], synthetic.ravel()):
                    values[reading_id] = round(float(value), 3)
                previous = event['cartridge']
            answer['measurements'] = [dict(row, value=values[row['reading_id']]) for row in answer['measurements']]
        return robot_free.evaluate_episode(lab, answer)['passed']


class GuessControls(unittest.TestCase):
    def test_full_protocol_fabricated_reports(self):
        for task, attempt in (('powder', powder_attempt), ('adsorption', adsorption_attempt)):
            for level in ('L1', 'L2', 'L3'):
                passed = sum(int(attempt(seed, level, True)) for seed in range(300))
                with self.subTest(task=task, level=level):
                    self.assertLessEqual(passed, 6, (task, level, passed))
