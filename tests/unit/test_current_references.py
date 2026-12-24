"""Regressions for the current developer-reference/public-submit boundary."""
import inspect
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from phybench.core.execution import MAX_TOOL_REQUESTS, request_count
from phybench.robot_free.current_reference import ReferenceSession
from phybench.robot_free.isolation import dispatch, public_tools
from phybench.robot_free.plugins import ROBOT_FREE_PLUGINS, get_robot_free_plugin


class CurrentReferenceTests(unittest.TestCase):
    def test_sparse_fault_reference_regressions_keep_scientific_and_review_checks(self):
        tasks = (
            'damped_oscillator_identification', 'coupled_mode_identification',
            'electrochemical_impedance_identification', 'hall_transport_identification',
            'hysteresis_memory_identification', 'resistivity_interface_identification',
            'viscoelastic_recovery_identification',
        )
        for task in tasks:
            plugin = get_robot_free_plugin(task)
            for factory in (plugin.create_lab, plugin.create_visual_lab):
                for level in ('L2', 'L4'):
                    with self.subTest(task=task, factory=factory.__name__, level=level), tempfile.TemporaryDirectory() as tmp:
                        lab = factory(seed=0, difficulty=level, output_dir=tmp)
                        plugin.reference_solve(lab)
                        answer = lab.submitted_answer
                        self.assertTrue(answer['measurement_assessment']['affected_readings'])
                        result = plugin.evaluate_episode(lab, answer)
                        self.assertTrue(result['passed'], result['failed_gates'])
                        self.assertLessEqual(request_count(lab), MAX_TOOL_REQUESTS)
                        review = dict(anomaly_detected=False, affected_readings=[])
                        wrong = plugin.evaluate_episode(lab, dict(answer, measurement_assessment=review))
                        self.assertTrue(wrong['valid'])
                        self.assertEqual(wrong['failed_gates'], ['measurement_diagnosis'])

    def test_membrane_long_histories_remain_within_expression_budget(self):
        import numpy as np
        from phybench.core.discovery_result import validate
        from phybench.robot_free.reference_encodings import encode
        from phybench.tasks.membrane_transport_identification.model import advance
        cases=[([2.6287470499267704,.27552259977344384,17.409049558817856,0.,0.],
                [[15.18,.149,18.07,1.3],[11.08,.128,12.95,1.64],[6.99,.232,25.17,1.85],[7.88,.176,22.59,1.58]]),
               ([2.0950486668104316,.27614746807404633,21.22789981780052,0.,0.],
                [[10.06,.096,31.41,1.99],[11.62,.177,47.58,.99],[15.67,.138,13.27,1.98],[4.33,.221,38.82,1.94]])]
        for parameters,history in cases:
            model=encode('membrane_transport_identification',SimpleNamespace(parameters=parameters))
            predicted=validate('membrane_transport_identification',model).run({'history':history})
            state=0.
            for pressure,crossflow,feed,duration in history:
                actual,state=advance(parameters,state,pressure=pressure,crossflow=crossflow,feed=feed,duration=duration)
            np.testing.assert_allclose([predicted['collection_mass_g'],predicted['permeate_conductivity_ms_cm']],actual,rtol=1e-9,atol=1e-9)

    def test_every_registered_reference_uses_current_boundary(self):
        self.assertEqual(len(ROBOT_FREE_PLUGINS), 50)
        for task, plugin in ROBOT_FREE_PLUGINS.items():
            with self.subTest(task=task):
                reference = plugin.reference_solve
                if getattr(reference, 'reference_protocol', None) == 'current-public-submit-v1':
                    continue
                # Research labs use their own display-reference adapter, which
                # sends submissions through the same public broker.
                from phybench.robot_free.research_lab import DisplayReference
                self.assertIs(reference.__globals__.get('DisplayReference'), DisplayReference)
                self.assertIn('ref.submit(', inspect.getsource(reference))

    def test_fitted_draft_does_not_submit_or_unlock_lab(self):
        class Lab:
            def submit(self, x, **kwargs):
                raise AssertionError('Native submit must not be invoked for a draft')
        lab=Lab();session=ReferenceSession(lab)
        session.submit(3, extra=4)
        self.assertEqual(session.submitted_answer, {'x':3,'extra':4})
        with self.assertRaises(AttributeError):session._model
        with self.assertRaises(AttributeError):session.truth

    def test_ammeter_fault_index_addresses_all_display_rows(self):
        from phybench.tasks.ammeter_calibration_fault.measurement_targets import private_measurement_targets
        rows=[dict(reading_id=str(i),instrument=q) for i,q in enumerate(('deflection_div','reference_v','deflection_div','reference_v'))]
        lab=SimpleNamespace(task_id='ammeter_calibration_fault',difficulty='L2',_model=SimpleNamespace(anomalies=[2]),_displayed=rows)
        self.assertEqual(private_measurement_targets(lab),[dict(observation={'reading_id':'2'},quantity='deflection_div')])

    def test_ester_fault_index_counts_reaction_samples(self):
        from phybench.tasks.isopentyl_acetate_prep.measurement_targets import private_measurement_targets
        lab=SimpleNamespace(task_id='isopentyl_acetate_prep',difficulty='L2',_model=None,
            anomaly_used=True,anomaly_event=0,anomaly_channel=0,
            assays=[dict(index=0,kind='standard'),dict(index=1,kind='standard'),dict(index=2,kind='reaction')],
            _displayed=[dict(reading_id=str(i),event=i,instrument='gc_ester') for i in range(3)])
        self.assertEqual(private_measurement_targets(lab),[dict(observation={'reading_id':'2'},quantity='gc_ester')])

    def test_calibration_residual_resolves_two_faults_in_a_triplet(self):
        from phybench.robot_free.reference_review import observation_review
        records=[dict(deflection_id=str(i),range_name='low',source_setting=.1,
                      revision=0,reference_v=.1,deflection=v)
                 for i,v in enumerate((15.,10.,6.))]
        lab=SimpleNamespace(task_id='ammeter_calibration_fault',records=records,_displayed=[])
        draft=dict(response_coefficients={'low':[0.,100.]},fault_type='none',zero_offset_div=0.)
        review=observation_review(lab,draft)
        self.assertEqual(review['status'],'questioned')
        self.assertEqual({r['observation']['reading_id'] for r in review['readings']},{'0','2'})

    def test_coupled_assay_reduced_fit_avoids_flat_full_model_plateau(self):
        plugin=get_robot_free_plugin('coupled_assay_diagnosis')
        with tempfile.TemporaryDirectory() as folder:
            lab=plugin.create_lab(seed=23,difficulty='L1',output_dir=folder)
            plugin.reference_solve(lab)
            self.assertTrue(plugin.evaluate_episode(lab,lab.submitted_answer)['passed'])
            self.assertFalse(lab.submitted_answer['measurement_assessment']['anomaly_detected'])

    def test_nmr_visual_calibration_uses_explicit_display_oracle(self):
        plugin=get_robot_free_plugin('nmr_mixture_identification')
        for level in ('L1','L2','L3','L4'):
            with self.subTest(level=level),tempfile.TemporaryDirectory() as folder:
                lab=plugin.create_visual_lab(seed=7,difficulty=level,output_dir=folder)
                plugin.reference_solve(lab)
                self.assertTrue(plugin.evaluate_episode(lab,lab.submitted_answer)['passed'])

    def test_current_circuit_public_submission_and_first_freeze(self):
        plugin=get_robot_free_plugin('circuit')
        for level in ('L1','L2','L3','L4'):
            for visual in (False,True):
                with self.subTest(level=level,visual=visual),tempfile.TemporaryDirectory() as directory:
                    lab=(plugin.create_visual_lab if visual else plugin.create_lab)(seed=7,difficulty=level,output_dir=directory)
                    tools=public_tools(lab);plugin.reference_solve(lab)
                    self.assertIn('response_model',lab.submitted_answer)
                    self.assertTrue(plugin.evaluate_episode(lab,lab.submitted_answer)['passed'])
                    calls=[r for r in lab._transcript if r.get('type')=='tool_call']
                    self.assertEqual(sum(r['name']=='submit' for r in calls),1)
                    self.assertLessEqual(len(calls),200)
                    self.assertFalse(any(r['name'] in ('commit_prediction','calculate_response') for r in calls))
                    self.assertFalse(dispatch(tools,dict(name='set_rheostat',args=[],kwargs=dict(resistance_ohm=5.)))['success'])


if __name__=='__main__':unittest.main()
