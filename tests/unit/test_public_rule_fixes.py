from phybench.tasks import get_task
from tests.unit.diagnosis_result_cases import assert_diagnosis_case
from tests.unit.outcome_cases import assert_outcome_case
"""Public-rule regressions with real acquisitions; no rendered-pixel claims."""
import tempfile
import unittest
from pathlib import Path

import numpy as np

from phybench.robot_free.plugins import get_robot_free_plugin
from phybench.tasks.circuit import robot_free as circuit
from phybench.tasks.calorimetry import robot_free as calorimetry
from phybench.tasks.ph_meter_fault import robot_free as ph_meter
from phybench.tasks.friction.contract import evidence_requirements as friction_requirements
from phybench.tasks.rc_circuit_fault import robot_free as rc
from phybench.tasks.rc_circuit_fault.contract import SUBMISSION_CONTRACT as EVIDENCE_PROMPT
from phybench.tasks.titration import evaluator as titration_scoring
from phybench.tasks.titration.contract import evidence_requirements as titration_requirements
from tools.evaluation.run_numerical_model import numeric_task


class PublicRuleTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.output = Path(directory.name)

    def test_added_rules_identical_across_tracks_and_levels(self):
        for task_id in ('circuit', 'calorimetry', 'ph_meter_fault', 'gravity', 'friction'):
            plugin = get_robot_free_plugin(task_id)
            observed = []
            for factory in (plugin.create_lab, plugin.create_visual_lab):
                for level in get_task(task_id).metadata['difficulties']:
                    lab = factory(seed=7, output_dir=self.output, difficulty=level)
                    if task_id=='ph_meter_fault':
                        self.assertNotIn('evidence_requirements',lab.public_setup())
                        observed.append(lab.public_setup());continue
                    rules = lab.help()['observation']['evidence_requirements']
                    self.assertEqual(rules, lab.public_setup()['evidence_requirements'])
                    observed.append(rules)
                    numeric = plugin.create_lab(seed=7, output_dir=self.output, difficulty=level)
                    nt = numeric_task(task_id, numeric)
                    if task_id in ('gravity', 'ph_meter_fault', 'friction'):
                        self.assertNotIn('evidence_requirements', nt.task_prompt)
                        self.assertTrue(next(t for t in nt.tools if t['name'] == 'submit')['description'])
                    else:
                        self.assertIn('evidence_requirements', nt.task_prompt)
            self.assertTrue(all(row == observed[0] for row in observed), task_id)

    def test_friction_rules_follow_current_contract_without_active_case_markers(self):
        from phybench.tasks.friction.contract import SUBMISSION_CONTRACT
        rules=friction_requirements()
        self.assertEqual(rules['minimum_static_reports'],4)
        self.assertEqual(rules['minimum_angle_readings'],5)
        self.assertEqual(rules['minimum_dynamic_conditions'],3)
        self.assertEqual(rules['maximum_threshold_bracket_deg'],2.)
        self.assertEqual(rules['details'],SUBMISSION_CONTRACT)
        self.assertTrue({'outlier','difficulty','active','noise'}.isdisjoint(rules))

    def test_numeric_ph_prompt_uses_current_result_contract(self):
        assert_diagnosis_case(self,'ph_meter_fault','public')

    def test_titration_suspect_thresholds_are_public(self):
        rubric = titration_requirements()['suspect_display_recheck']
        self.assertEqual(rubric['minimum_curve_evidence_score'], titration_scoring.ANOMALY_RECHECK_CURVE_SCORE)
        self.assertEqual(rubric['maximum_distance_from_suspect_volume_ml'], titration_scoring.ANOMALY_RECHECK_WINDOW_ML)

    def test_extra_single_acquisition_does_not_invalidate_core_repeats(self):
        for module in (circuit, calorimetry):
            for factory in (module.create_lab, module.create_visual_lab):
                with self.subTest(task=module.__name__, track=factory.__name__):
                    lab = factory(seed=7, output_dir=self.output, difficulty='L2')
                    original_submit = lab.submit

                    def submit_with_exploration(*args, **kwargs):
                        if module is circuit:
                            lab.set_rheostat(9.0)
                            lab.close_switch()
                            row = lab.readings[-1]
                            extra = {k: row[k] for k in ('voltage_v', 'current_a')}
                            lab.open_switch()
                        else:
                            lab.wait(5.0)
                            extra = {k: lab.readings[-1][k] for k in ('place', 'time_s', 'temperature_c')}
                        kwargs['measurements'] = kwargs['measurements'] + [extra]
                        return original_submit(*args, **kwargs)

                    lab.submit = submit_with_exploration
                    module.reference_solve(lab)
                    result = module.evaluate_episode(lab, lab.submitted_answer)
                    self.assertTrue(result['passed'], result['reason'])

    def test_ph_result_does_not_require_prospective_buffer(self):
        assert_diagnosis_case(self,'ph_meter_fault','history')

    def test_three_core_conditions_required_and_anomaly_cannot_be_omitted(self):
        for module, gate in ((circuit, 'loads_repeated'), (calorimetry, 'temperatures_repeated')):
            lab = module.create_lab(seed=7, output_dir=self.output, difficulty='L2')
            module.reference_solve(lab)
            if module is circuit:
                readings = [r for r in lab.readings if r['closed'] and r['independent']]
                key = lambda r: r['rheostat_ohm']
                report = lambda r: {k: r[k] for k in ('voltage_v', 'current_a')}
            else:
                readings = [r for r in lab.readings if r['time_s'] is not None and r['time_s'] > 0]
                key = lambda r: r['time_s']
                report = lambda r: {k: r[k] for k in ('place', 'time_s', 'temperature_c')}
            conditions = sorted({key(r) for r in readings})[:3]
            if module is calorimetry:
                # Cover the current heating/cooling contract as well as repeats.
                conditions = [10.0, 60.0, 90.0]
            rows = [report(r) for r in readings if key(r) in conditions]
            if module is calorimetry:
                # Preserve the independent forecast check while testing core repeats.
                # Omitting its future observation would fail heat_balance_fit for an unrelated reason.
                import json
                prediction = next(json.loads(h['prediction']) for h in lab.hypotheses
                                  if h.get('prediction', '').startswith('{'))
                rows += [r for r in lab.submitted_answer['measurements']
                         if r['time_s'] is None or r['time_s'] == prediction['time_s']]
            answer = dict(lab.submitted_answer, measurements=rows)
            self.assertTrue(module.evaluate_episode(lab, answer)['passed'])
            anomaly = report(lab.readings[lab._model._anomaly_index])
            self.assertIn(anomaly, rows)
            without_anomaly = [r for r in rows if r != anomaly]
            result = module.evaluate_episode(lab, dict(answer, measurements=without_anomaly))
            self.assertIn(gate, result['failed_gates'])
            self.assertIn('readings_match_instruments', result['failed_gates'])
            incomplete = list(rows)
            incomplete.remove(report(next(r for r in readings if key(r) == conditions[-1])))
            self.assertIn(gate, module.evaluate_episode(lab, dict(answer, measurements=incomplete))['failed_gates'])

    def test_already_closed_switch_does_not_create_independent_repeats(self):
        lab = circuit.create_lab(seed=7, output_dir=self.output, difficulty='L2')
        lab.state_hypothesis('linear cell', 'voltage falls as current increases')
        rows = []
        for load in (3., 8., 16.):
            lab.set_rheostat(load)
            for _ in range(3):
                lab.close_switch()
                rows.append({k: lab.readings[-1][k] for k in ('voltage_v', 'current_a')})
            lab.open_switch()
        self.assertEqual(sum(r['independent'] for r in lab.readings), 3)
        truth = lab.truth()  # Isolate the process failure with a privileged conclusion.
        answer = dict(emf_v=truth['emf_v'], internal_resistance_ohm=truth['internal_resistance_ohm'], measurements=rows)
        self.assertIn('loads_repeated', circuit.evaluate_episode(lab, answer)['failed_gates'])

    def test_rc_acceptance_uses_diagnosis_and_actual_repair(self):
        assert_outcome_case(self,'rc_circuit_fault','no_report')
        assert_outcome_case(self,'rc_circuit_fault','wrong_result')


if __name__ == '__main__':
    unittest.main()
