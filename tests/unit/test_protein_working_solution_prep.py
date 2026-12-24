"""Scientific invariants and alternate strategies for the protein review pilot."""
import copy
import tempfile
import unittest
from phybench.tasks.protein_working_solution_prep import robot_free as api


class ProteinWorkingSolutionPrepTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)

    def lab(self, seed=0, level='L1'):
        return api.create_lab(seed=seed, difficulty=level, output_dir=self.directory.name)

    def test_dilution_and_standard_addition_are_both_valid_strategies(self):
        for level in ('L1', 'L2', 'L3', 'L4'):
            for route in ('dilution', 'spike'):
                lab = self.lab(level=level)
                api.reference_solve(lab, route=route)
                self.assertTrue(api.evaluate_episode(lab, lab.submitted_answer)['passed'])
                removed = sum(t['protein_mg'] for t in lab.tubes if t['source']=='product')
                self.assertAlmostEqual(lab.protein+removed, 10*lab.public_setup()['target_mg_ml'], delta=.003)

    def test_ignoring_feedback_can_make_the_real_product_fail(self):
        lab = self.lab()
        api.reference_solve(lab, ignore_feedback=True)
        self.assertTrue(lab.submitted_answer['measurements'])
        self.assertFalse(api.evaluate_episode(lab, lab.submitted_answer)['passed'])

    def test_every_seeded_fault_source_and_position_has_a_feasible_solution(self):
        seen = set()
        for level, seed in ((level, seed) for level in ('L2', 'L4') for seed in range(40)):
            lab = self.lab(seed, level)
            key = level, lab._fault.source, lab._fault.position
            if key in seen: continue
            seen.add(key)
            api.reference_solve(lab)
            self.assertTrue(api.evaluate_episode(lab, lab.submitted_answer)['passed'])
            bad = {r[2] for r in lab._fault.records if r[-1]}
            self.assertEqual(len(bad), 1)
            for _, source, specimen, group, value, _ in lab._fault.records:
                delta = 35. if source=='water' else .08
                self.assertEqual(lab._fault.value(source, specimen, group, value, delta), value)
        self.assertEqual(len(seen), 12)

    def test_invalid_controls_preserve_material(self):
        for value in (True, float('nan'), float('inf'), -1, 1e9):
            lab = self.lab()
            before = copy.deepcopy(lab.truth())
            self.assertFalse(lab.dispense_stock(value)['success'])
            self.assertEqual(before, lab.truth())

    def test_l4_actual_reread_is_fixed_and_new_specimens_recover(self):
        seen = set()
        for seed in range(40):
            lab = self.lab(seed, 'L4')
            source = lab._fault.source
            key = source, lab._fault.position
            if key in seen: continue
            seen.add(key)
            values = []
            for _ in range(3):
                if source == 'water':
                    lab.dispense_water_check(100)
                else:
                    tid = lab.take_aliquot(source, 100)['observation']['tube_id']
                    lab.add_buffer(tid, 900); lab.add_dye(tid); lab.incubate(tid, 10)
                    lab.measure_absorbance(tid)
                value = lab.reference_readings()[-1]['value']
                values.append(value)
                cached = lab.read_instruments()['observation']['current']
                self.assertEqual(cached[-1]['value'], value)
                if source != 'water':
                    lab.measure_absorbance(tid)
                    self.assertEqual(lab.reference_readings()[-1]['value'], value)
            self.assertAlmostEqual(max(values)-min(values), 35. if source=='water' else .08, places=4)
            self.assertEqual(values.count(min(values)), 2)
        self.assertEqual(len(seen), 6)
