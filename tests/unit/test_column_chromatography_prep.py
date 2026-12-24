"""CPU scientific and workflow contracts; RTX validation is tracked separately."""
import copy
import tempfile
import unittest
from pathlib import Path
from phybench.tasks.column_chromatography_prep.robot_free import create_lab, reference_solve, evaluate_episode
from phybench.tasks.column_chromatography_prep.model import ColumnChromatographyModel, FEED_MG, LEVELS
from phybench.tasks.column_chromatography_prep.evaluator import TOLERANCES
from phybench.robot_free.measured_lab import reading_evidence

class ColumnContracts(unittest.TestCase):
    def test_product_detector_reading_tolerance(self):
        with tempfile.TemporaryDirectory() as directory:
            lab = create_lab(seed=8, difficulty='L2', output_dir=Path(directory))
            lab.product_a=10.;lab.product_b=1.;lab.mix_product()
            sample=lab.take_product_sample()['observation']['sample_id'];lab.assay_product(sample)
            lab.set_eluent(.5);lab.load_column();lab.advance_column(1.);lab.assay_fraction(0)
            for instrument in ('detector_a_fraction', 'detector_b_fraction'):
                row = next(r for r in lab._displayed if r['instrument'] == instrument)
                for delta, expected in ((0.0004, True), (0.0006, False), (0.001, False)):
                    reported = copy.deepcopy(row)
                    reported['value'] += delta
                    ids, _, _ = reading_evidence(lab, {'measurements': [reported]}, TOLERANCES)
                    self.assertEqual(row['reading_id'] in ids, expected, (instrument, delta))
            for instrument in ('fraction_a_mg', 'fraction_b_mg'):
                row = next(r for r in lab._displayed if r['instrument'] == instrument)
                for delta, expected in ((0.004, True), (0.006, False)):
                    reported = copy.deepcopy(row)
                    reported['value'] += delta
                    ids, _, _ = reading_evidence(lab, {'measurements': [reported]}, TOLERANCES)
                    self.assertEqual(row['reading_id'] in ids, expected, (instrument, delta))

    def test_reference_reserves_mass_for_independent_product_samples(self):
        with tempfile.TemporaryDirectory() as directory:
            lab=create_lab(seed=71,difficulty='L3',output_dir=Path(directory))
            reference_solve(lab)
            result=evaluate_episode(lab,lab._submitted_answer)
            self.assertTrue(result['passed'],result['failed_gates'])

    def test_fixed_collection_window_cannot_replace_fraction_feedback(self):
        passed=0
        for seed in range(300):
            model=ColumnChromatographyModel(seed=seed,difficulty='L1')
            cuts=[model.interval_release(.5,i,i+1) for i in range(4,11)]
            a=sum(c['A'] for c in cuts if c['A']+c['B']>=.35)
            b=sum(c['B'] for c in cuts if c['A']+c['B']>=.35)
            passed+=int(a+b>0 and a/(a+b)>=.9 and a>=.3*FEED_MG*model.feed_a_fraction+.4)
        self.assertLess(passed,150)

    def test_l3_reachable_but_no_universal_fixed_eluent(self):
        strengths = [.25 + i*.05 for i in range(12)]
        fixed_passes = [0] * len(strengths)
        for seed in range(300):
            model = ColumnChromatographyModel(seed=seed, difficulty='L3')
            attainable = False
            for index, strength in enumerate(strengths):
                cuts = [model.interval_release(strength, i, i+1) for i in range(24)]
                recovered = sum(c['A'] for c in cuts if c['A']+c['B'] >= .35 and c['A']/(c['A']+c['B']) >= .9)
                passed = recovered >= .30*FEED_MG*model.feed_a_fraction + .4
                fixed_passes[index] += int(passed)
                attainable |= passed
            self.assertTrue(attainable, seed)
        self.assertLess(max(fixed_passes), 180, fixed_passes)
    def test_reference_and_evidence_ablation(self):
        with tempfile.TemporaryDirectory() as directory:
            for level in LEVELS:
                for seed in range(20):
                    lab=create_lab(seed=seed,difficulty=level,output_dir=Path(directory)/level/str(seed))
                    reference_solve(lab)
                    result=evaluate_episode(lab,lab._submitted_answer)
                    self.assertTrue(result['passed'],(level,seed,result))
                    broken=copy.deepcopy(lab._submitted_answer)
                    broken['measurements']=[]
                    self.assertTrue(evaluate_episode(lab,broken)['passed'])
    def test_fresh_spots_and_isocratic_lock(self):
        with tempfile.TemporaryDirectory() as directory:
            lab=create_lab(seed=0,output_dir=Path(directory))
            self.assertFalse(lab.develop_plate(0,.5)['success'])
            self.assertTrue(lab.spot_sample()['success'])
            self.assertTrue(lab.develop_plate(0,.5)['success'])
            self.assertFalse(lab.develop_plate(0,.5)['success'])
            lab.set_eluent(.5)
            lab.load_column()
            self.assertFalse(lab.set_eluent(.6)['success'])
            self.assertEqual(lab.strength,.5)
    def test_integrated_release_conserves_each_component(self):
        for level in LEVELS:
            for seed in range(20):
                model=ColumnChromatographyModel(seed=seed,difficulty=level)
                for strength in (.25,.5,.8):
                    # Wider retention in v1.2 can put the B tail beyond 60 mL.
                    # Integrate the complete elution rather than truncating it.
                    cuts=[model.interval_release(strength,i/4,(i+1)/4) for i in range(480)]
                    for key,mass in (('A',FEED_MG*model.feed_a_fraction),('B',FEED_MG*(1-model.feed_a_fraction))):
                        self.assertAlmostEqual(sum(c[key] for c in cuts),mass,places=5)

    def test_detector_precision_and_diagnostic_failures(self):
        with tempfile.TemporaryDirectory() as directory:
            lab=create_lab(seed=8,difficulty='L2',output_dir=Path(directory))
            reference_solve(lab)
            self.assertTrue(evaluate_episode(lab,lab._submitted_answer)['passed'])
            self.assertTrue(all(round(r['value'],2)==r['value'] for r in lab._displayed if r['instrument'] in ('fraction_a_mg','fraction_b_mg')))
            for diagnostics in (None,[],{},False,'wrong'):
                answer=copy.deepcopy(lab.submitted_answer)
                answer.update(measurements=diagnostics,reasoning=diagnostics)
                result=evaluate_episode(lab,answer)
                self.assertTrue(result['passed'])
                self.assertIsNone(result['outcome']['evidence_sufficient'])

    def test_post_load_mutation_failure_preserves_scientific_state(self):
        with tempfile.TemporaryDirectory() as directory:
            lab=create_lab(seed=2,output_dir=Path(directory))
            lab.set_eluent(.5);lab.load_column();before=(lab.strength,lab.column_volume,len(lab.fractions))
            self.assertFalse(lab.set_eluent(.6)['success'])
            self.assertEqual((lab.strength,lab.column_volume,len(lab.fractions)),before)

if __name__=='__main__': unittest.main()
