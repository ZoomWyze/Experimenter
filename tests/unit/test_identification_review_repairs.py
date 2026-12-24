"""Scientific counterexamples for the per-experiment review remediation."""
import copy
import importlib
import itertools
import math
import tempfile
import unittest
from pathlib import Path

import numpy as np

from tools.evaluation.audit_identification_result_only import truth_answer, evaluate


class IdentificationReviewRepairsTests(unittest.TestCase):
    def lab(self, task, seed=7, level='L1'):
        folder=tempfile.TemporaryDirectory();self.addCleanup(folder.cleanup)
        api=importlib.import_module(f'phybench.tasks.{task}.robot_free')
        return api.create_lab(seed=seed,difficulty=level,output_dir=Path(folder.name))

    def test_fixed_textbook_calorimetry_answer_does_not_cover_specimen_range(self):
        from phybench.tasks.calorimetry.model import CalorimetryModel
        models=[CalorimetryModel(seed=s,difficulty='L1') for s in range(1000)]
        self.assertLess(min(m.delta_h_kj_per_mol for m in models),-63)
        self.assertGreater(max(m.delta_h_kj_per_mol for m in models),-43)
        for model in (min(models,key=lambda m:m.delta_h_kj_per_mol),max(models,key=lambda m:m.delta_h_kj_per_mol)):
            lab=self.lab('calorimetry',model.seed);answer=truth_answer(lab)
            self.assertTrue(evaluate(lab,answer)['passed'])
            answer.update(delta_h_kj_per_mol=-57.,delta_t_k=57/8.36,
                max_temperature_c=answer['initial_temperature_c']+57/8.36)
            self.assertFalse(evaluate(lab,answer)['passed'])
        # The broader reaction distribution remains within the thermometer.
        for model in models[::11]:
            self.assertTrue(all(10 < model.mixture_temperature(t) < 50 for t in (0,8,45,150,300)))

    def test_calorimetry_quantized_observations_recover_extreme_enthalpies(self):
        from phybench.tasks.calorimetry.model import CalorimetryModel
        from phybench.tasks.calorimetry.robot_free import reference_solve
        seeds=sorted(range(100),key=lambda s:CalorimetryModel(seed=s).delta_h_kj_per_mol)
        for seed in (seeds[0],seeds[-1]):
            for level in ('L1','L2','L3','L4'):
                with self.subTest(seed=seed,level=level):
                    lab=self.lab('calorimetry',seed,level);reference_solve(lab)
                    self.assertTrue(evaluate(lab,lab.submitted_answer)['passed'])

    def test_double_slit_accepts_periodic_phases_and_rejects_different_phase(self):
        for level in ('L1','L3','L4'):
            lab=self.lab('double_slit_geometry_identification',level=level);answer=truth_answer(lab)
            for multiple in (-2,-1,0,1,2):
                phase=answer['phase_offset_rad']+multiple*math.pi
                self.assertTrue(evaluate(lab,{**answer,'phase_offset_rad':phase})['passed'])
            self.assertFalse(evaluate(lab,{**answer,'phase_offset_rad':answer['phase_offset_rad']+.061})['passed'])

    def test_missing_orders_counterexample_changes_nonempty_truth(self):
        lab=self.lab('double_slit_geometry_identification');answer=truth_answer(lab)
        self.assertTrue(answer['missing_orders'])
        self.assertFalse(evaluate(lab,{**answer,'missing_orders':[]})['passed'])
        wrong=copy.deepcopy(answer);wrong['missing_orders']=wrong['missing_orders'][1:]
        self.assertFalse(evaluate(lab,wrong)['passed'])


    def test_indicator_equivalence_accepts_suitable_and_rejects_unsuitable(self):
        from phybench.tasks.titration.model import INDICATORS
        lab=self.lab('titration');answer=truth_answer(lab);allowed=lab.truth()['acceptable_indicators']
        self.assertGreater(len(allowed),1)
        for indicator in allowed:self.assertTrue(evaluate(lab,{**answer,'recommended_indicator':indicator})['passed'])
        for indicator in set(INDICATORS)-set(allowed):
            self.assertFalse(evaluate(lab,{**answer,'recommended_indicator':indicator})['passed'])

    def test_nmr_component_and_tree_edge_order_are_scientifically_equivalent(self):
        lab=self.lab('nmr_mixture_identification',level='L4');answer=truth_answer(lab)
        for order in itertools.permutations(range(3)):
            candidate=copy.deepcopy(answer);candidate['components']=[candidate['components'][k] for k in order]
            for component in candidate['components']:
                component['windows'].reverse();component['edges']=[list(reversed(e)) for e in reversed(component['edges'])]
            self.assertTrue(evaluate(lab,candidate)['passed'])
        candidate=copy.deepcopy(answer);candidate['components'][0]['diffusion']+=.021
        self.assertFalse(evaluate(lab,candidate)['passed'])

    def test_thermal_unknown_variants_are_independent_of_seed_parity_and_paired(self):
        from phybench.tasks.thermal_conductivity_identification.model import ThermalConductivityModel
        observed={0:set(),1:set()}
        for seed in range(100):
            a=ThermalConductivityModel(seed=seed,difficulty='L3');b=ThermalConductivityModel(seed=seed,difficulty='L4')
            observed[seed%2].add(a.model_class);self.assertEqual(a.truth(),b.truth())
            self.assertEqual(a.temperature_profile(5),b.temperature_profile(5))
        self.assertEqual(observed[0],{'composite','temperature_dependent'})
        self.assertEqual(observed[1],observed[0])

    def test_nominal_michelson_unknown_variants_still_have_identifiable_curvature(self):
        from phybench.tasks.michelson_refractivity_identification.model import MichelsonRefractivityIdentificationModel
        variants=set()
        for seed in range(100):
            model=MichelsonRefractivityIdentificationModel(seed=seed,difficulty='L3');variants.add(model.variant)
            # This second difference is zero for every shared linear coefficient
            # and intercept. Any affine refit has max residual >=|difference|/4.
            difference=model.fringe_count(80)-2*model.fringe_count(100)+model.fringe_count(120)
            self.assertGreater(abs(difference)/4,.01)
            self.assertGreaterEqual(abs(model.window_term),1.8)
        self.assertEqual(len(variants),4)

    def test_public_help_does_not_require_old_prediction_or_transcription_protocol(self):
        from phybench.tasks.string_resonance_identification.contract import INSTRUMENT_HELP
        from phybench.tasks.viscoelastic_recovery_identification.contract import HELP
        from phybench.tasks.titration.contract import INSTRUMENT_HELP as TITRATION_HELP
        self.assertNotIn('Bracket four',INSTRUMENT_HELP)
        self.assertNotIn('BEFORE the first acquisition',INSTRUMENT_HELP)
        self.assertNotIn('must be retained',HELP)
        self.assertNotIn('Initial readings are required',TITRATION_HELP)
        for task in ('string_resonance_identification','viscoelastic_recovery_identification','michelson_refractivity_identification','titration'):
            lab=self.lab(task,level='L4');answer=truth_answer(lab)
            answer.update(measurements={'bad':float('nan')},reasoning=False)
            self.assertTrue(evaluate(lab,answer)['passed'])

    def test_sensitivity_designs_obey_enzyme_and_electrode_controls(self):
        from tools.evaluation.identification_identifiability import design
        enzyme=design('enzyme_inhibition_identification',7,'L3')
        for s,i,t in enzyme.controls:
            self.assertTrue(.05<=s<=8 and 0<=i<=1.5 and s/.01+i/.005<=980)
            self.assertTrue(0<=t<=120)
        resistivity=design('resistivity_interface_identification',7,'L3')
        for c,a,_ in resistivity.controls:
            self.assertTrue(all(abs(v/2-round(v/2))<1e-9 and -18<=v<=18 for v in (c-1.5*a,c-.5*a,c+.5*a,c+1.5*a)))


if __name__=='__main__':unittest.main()
