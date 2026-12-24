"""Seed-2 scientific design regression and paired acquisition semantics."""
import copy
import tempfile
import unittest
from pathlib import Path

from phybench.tasks import get_task
from phybench.tasks.restriction_map_identification.baseline import (
    LADDER_BP, pure_parent_certificate,
)
from phybench.tasks.restriction_map_identification.model import RestrictionModel
from phybench.tasks.restriction_map_identification import robot_free as api


class RestrictionMapTwoAxisTests(unittest.TestCase):
    def test_mass_decoded_parent_identity_survives_distance_rounding(self):
        from phybench.tasks.restriction_map_identification.reference_agent import reference_solve
        from tools.evaluation.audit_restriction_map_result_only import heldout_prediction
        for level in ('L1', 'L2'):
            with self.subTest(level=level), tempfile.TemporaryDirectory() as tmp:
                lab = api.create_lab(seed=18, difficulty=level, output_dir=tmp)
                answer = reference_solve(lab, submit=False)
                heldout_prediction(lab, answer)
                self.assertTrue(lab.submit(**answer)['success'])
                self.assertTrue(api.evaluate_episode(lab, answer)['passed'])

    def test_numeric_and_visual_use_identical_quantized_events(self):
        from tools.evaluation.audit_restriction_map_result_only import prepare, image
        for level in ('L1', 'L2', 'L3', 'L4'):
            with self.subTest(level=level), tempfile.TemporaryDirectory() as tmp:
                outputs = []
                for factory in (api.create_lab, api.create_visual_lab):
                    lab = factory(seed=2, difficulty=level, output_dir=tmp)
                    lane = prepare(lab, 'A')
                    outputs.append([image(lab, lane) for _ in range(4)])
                self.assertEqual(*outputs)

    def test_original_seed2_counterexample_is_not_declared_excluded(self):
        # Preserve the old counterexample independently of runs/ snapshots.
        old = RestrictionModel.__new__(RestrictionModel)
        old.a, old.b = (29, 47, 67, 85), (5, 11, 24, 61)
        old.scale_bp, old.length_units = 108., 96
        old.offset_mm, old.slope_mm = 85., 18.
        self.assertFalse(any(c['certificate']['excluded'] for c in old.baseline_certificates()))

    def test_seed2_and_other_degenerate_maps_are_resampled_by_science_rule(self):
        for seed in (2, 11, 16):
            a, b = RestrictionModel(seed, 'L3'), RestrictionModel(seed, 'L4')
            self.assertEqual(a.truth(), b.truth())
            self.assertGreater(a.generation_attempt, 0)
            self.assertEqual(a.generation_attempt, b.generation_attempt)
            self.assertTrue(any(c['certificate']['admission_satisfied'] for c in a.baseline_certificates()))

    def test_certificate_accounts_for_all_calibration_errors_and_arbitrary_cut_counts(self):
        import math
        distance = lambda size: round(85 - 18 * math.log10(size / 100), 1)
        ladder = [distance(bp) for bp in LADDER_BP]
        # Many daughter multiplicities, variable total size and arbitrary sites
        # remain legal in the baseline. No count-of-sites shortcut is used.
        for pieces in ([100, 900], [200, 300, 500], [100]*10, [50]*20):
            c = pure_parent_certificate(ladder, distance(sum(pieces)),
                                        [distance(x) for x in set(pieces)])
            self.assertFalse(c['excluded'], pieces)
        c = pure_parent_certificate(ladder, distance(1000),
                                    [distance(x) for x in (200, 300, 700, 800)])
        self.assertTrue(c['admission_satisfied'])
        self.assertLessEqual(c['slope_interval_mm'][0], 18.)
        self.assertGreaterEqual(c['slope_interval_mm'][1], 18.)

    def test_baseline_samples_have_no_false_exclusion(self):
        for seed in range(30):
            model = RestrictionModel(seed, 'L1')
            self.assertFalse(any(c['certificate']['excluded'] for c in model.baseline_certificates()))

    def test_registered_levels_and_public_setup_are_shared(self):
        from phybench.studio.catalog import get_task_config
        task = get_task('restriction_map_identification')
        self.assertEqual(task.metadata['version'], '3.1')
        self.assertEqual(task.metadata['evaluation_protocol'], 'scientific-result-only-v1')
        self.assertEqual(task.metadata['condition_protocol'], 'law-observation-2x2-v1')
        self.assertEqual(tuple(task.metadata['difficulties']), ('L1','L2','L3','L4'))
        schema = next(t['parameters'] for t in get_task_config(task.id).tools if t['name'] == 'submit')
        self.assertEqual(set(schema['required']), {'total_length_bp', 'sites_a_bp', 'sites_b_bp'})
        with tempfile.TemporaryDirectory() as tmp:
            labs = [api.create_lab(seed=2, difficulty=d, output_dir=tmp) for d in task.metadata['difficulties']]
            self.assertTrue(all(l.public_setup() == labs[0].public_setup() for l in labs))

    def test_paired_physics_fixed_events_recovery_and_track_identity(self):
        for seed in (2, 7, 11, 16, 23):
            for ideal, real in (('L1','L2'), ('L3','L4')):
                for factory in (api.create_lab, api.create_visual_lab):
                    with self.subTest(seed=seed, pair=real, track=factory.__name__), tempfile.TemporaryDirectory() as tmp:
                        labs = [factory(seed=seed, difficulty=d, output_dir=tmp) for d in (ideal, real)]
                        outputs = []
                        for lab in labs:
                            t = lab.take_aliquot()['observation']['tube']
                            lab.add_enzyme(t, 'A'); lab.incubate(t)
                            lane = lab.load_lane(t)['observation']['lane']; lab.run_gel(lane)
                            values = []
                            for _ in range(4):
                                result = lab.image_lane(lane)
                                if factory is api.create_visual_lab:
                                    self.assertTrue(all('value' not in r for r in result['observation']['readings']))
                                state = copy.deepcopy(lab.scene_state())
                                lab.observe('band_table') if lab.visual_only else lab.read_instruments()
                                self.assertEqual(state, lab.scene_state())
                                ids = set(lab.events[-1]['reading_ids'])
                                values.append([r['value'] for r in lab._displayed if r['reading_id'] in ids])
                            outputs.append(values)
                        self.assertEqual(labs[0].truth(), labs[1].truth())
                        self.assertEqual(labs[0].lanes['0']['fragments'], labs[1].lanes['0']['fragments'])
                        different = [i for i, (a, b) in enumerate(zip(*outputs)) if a != b]
                        self.assertEqual(len(different), 1)
                        self.assertLess(different[0], 3)
                        self.assertEqual(outputs[0][-1], outputs[1][-1])
                        for i in different:
                            self.assertAlmostEqual(outputs[1][i][0] - outputs[0][i][0], .7)
                            self.assertEqual(outputs[0][i][1:], outputs[1][i][1:])

    def test_scene_binds_the_same_perturbed_display(self):
        from phybench.tasks.restriction_map_identification.assets import RestrictionMapIdentificationBench
        from tools.evaluation.audit_restriction_map_result_only import prepare, image
        class Face:
            def _bind_image(self, *args): self.bound = args
            def set_table(self, rows, **kw): self.rows = rows
            def set(self, *args): pass
        with tempfile.TemporaryDirectory() as tmp:
            lab = api.create_lab(seed=2, difficulty='L4', output_dir=tmp)
            lane = prepare(lab, 'A')
            for _ in range(3):
                values = image(lab, lane)
                if lab.events[-1]['anomaly']:
                    bench = RestrictionMapIdentificationBench.__new__(RestrictionMapIdentificationBench)
                    bench.faces = {view: Face() for view in ('gel','band_table','reaction_rack','recovery_station')}
                    bench.set_state(lab.scene_state())
                    expected = [(f'{x:.1f}',f'{y:.1f}') for x,y in zip(values[::2],values[1::2])]
                    self.assertEqual(bench.faces['band_table'].rows, expected)
                    self.assertEqual(bench.faces['gel'].bound[1][1], list(zip(values[::2],values[1::2])))


if __name__ == '__main__':
    unittest.main()
