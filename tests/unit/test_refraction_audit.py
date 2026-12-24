import copy
import inspect
import json
import math
import tempfile
import unittest
from pathlib import Path
from phybench.tasks.refraction.robot_free import create_lab,create_visual_lab,reference_solve
from phybench.tasks.refraction.evaluator import evaluate_episode
from phybench.tasks.refraction.inference import fit,resolve,repeated_baseline_rejection
from phybench.tasks.refraction.evidence import verify

class RefractionAuditTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
    def lab(self,seed=0,level='L2',visual=False):
        return (create_visual_lab if visual else create_lab)(seed=seed,difficulty=level,output_dir=self.tmp.name)
    def solved(self,**kw):
        # Exercise the optional prediction diagnostics locally. The current
        # public reference intentionally keeps these notes outside the lab.
        from phybench.tasks.refraction.reference import solve
        from phybench.core.measurement_diagnosis import targets
        lab=self.lab(**kw)
        answer=solve(lab,submit=False)
        readings=targets(lab)
        answer['measurement_assessment']=dict(anomaly_detected=bool(readings), affected_readings=readings)
        return lab,answer
    def look(self,lab,angle=40):
        lab.set_incident_angle(angle);lab.emit_laser();return lab.read_ray_points()['observation']
    def test_l1_l2_paired_science_noise_and_fixed_emission(self):
        for seed in range(10):
            a,b=self.lab(seed,'L1'),self.lab(seed,'L2')
            self.assertEqual(a._model.cauchy_a,b._model.cauchy_a);self.assertEqual(a._model.cauchy_b_um2,b._model.cauchy_b_um2)
            for angle in (40,40,40,65):self.look(a,angle);self.look(b,angle)
            self.assertEqual([r['latent_refracted_angle_deg'] for r in a.measurements],[r['latent_refracted_angle_deg'] for r in b.measurements])
            outliers=[i for i,r in enumerate(b.measurements) if r['is_outlier']]
            self.assertEqual(len(outliers),1)
            self.assertLess(outliers[0],3)
            self.assertEqual([r['displayed_refracted_angle_deg'] for i,r in enumerate(a.measurements) if i!=outliers[0]],[r['displayed_refracted_angle_deg'] for i,r in enumerate(b.measurements) if i!=outliers[0]])
    def test_repeat_is_same_coordinates_identity_and_one_event(self):
        lab=self.lab();first=self.look(lab)
        self.assertEqual(first,lab.read_ray_points()['observation']);self.assertEqual(len(lab.measurements),1)
        self.assertIsNone(lab.scene_state()['ghost_ray_angle_deg'])
    def test_non_delivered_first_emission_cannot_move_anomaly(self):
        from phybench.core.sparse_observation import sparse_fault
        seed=next(s for s in range(20) if sparse_fault(s,'refraction',0))
        lab=self.lab(seed=seed,visual=True);lab.emit_laser();first=lab._prepare_display()
        self.assertTrue(first['is_outlier']);self.assertEqual(lab.measurements,[])
        lab.emit_laser();second=lab._prepare_display()
        self.assertTrue(second['is_outlier']);self.assertEqual(lab.measurements,[])
    def test_visual_receipt_requires_selection_delivery_and_original_binding(self):
        lab=self.lab(visual=True);lab.emit_laser();args=dict(view='measurement',tag='a')
        obs=lab.observe(**args)['observation'];obs['image_path']=str(Path(self.tmp.name)/'a.png')
        lab.on_capture_succeeded('observe',args,obs);self.assertEqual(lab.measurements,[])
        lab.on_capture_prepared('observe',args,obs);lab.on_model_images_selected('observe',args,[]);lab.on_model_inputs_delivered();self.assertEqual(lab.measurements,[])
        lab.on_capture_prepared('observe',args,obs);old=lab._emission_id;lab.set_incident_angle(55);lab.emit_laser()
        lab.on_model_images_selected('observe',args,[obs]);self.assertEqual(lab.measurements,[])
        lab.on_model_inputs_delivered();self.assertEqual(lab.measurements[0]['emission_id'],old);self.assertEqual(lab.measurements[0]['incident_angle_deg'],30)
        self.assertFalse(lab.read_ray_points()['success'])
        self.assertNotIn('total_internal_reflection_visible',json.dumps(lab.transcript))
    def test_overview_and_failed_paths_are_not_evidence(self):
        lab=self.lab(visual=True);lab.emit_laser();args=dict(view='overview');obs=lab.observe(**args)['observation'];obs['image_path']=str(Path(self.tmp.name)/'o.png')
        lab.on_capture_prepared('observe',args,obs);lab.on_model_images_selected('observe',args,[obs]);lab.on_model_inputs_delivered();self.assertEqual(lab.measurements,[])
    def test_two_later_controls_resolve_without_hidden_metadata(self):
        lab=self.lab()
        for _ in range(3):self.look(lab)
        rows=lab.measurements
        for r in rows:
            r.pop('is_outlier');r.pop('latent_refracted_angle_deg');r.pop('ghost_ray_angle_deg')
        self.assertTrue(resolve(rows)[2]);self.assertEqual(len(resolve(rows)[1]),1)
        self.assertFalse(resolve(rows[:2])[2])
        other=self.lab();[self.look(other,a) for a in (30,40,55)]
        self.assertTrue(resolve(other.measurements)[2])
    def test_truth_free_evidence_and_reference_source(self):
        lab,answer=self.solved(level='L3')
        lab._model=None
        for r in lab._measurements:
            for key in ('is_outlier','latent_refracted_angle_deg','ghost_ray_angle_deg'):r.pop(key,None)
        self.assertTrue(all(c['passed'] for c in verify(lab,answer)))
        from phybench.tasks.refraction.reference import solve
        source=inspect.getsource(solve)
        for term in ('lab.measurements','lab._model','lab.truth','is_outlier'):self.assertNotIn(term,source)
    def test_common_function_supports_scientific_report_boundaries(self):
        for level in ('L1','L3'):
            lab,answer=self.solved(level=level)
            a,b=lab._model.cauchy_a,lab._model.cauchy_b_um2
            for factor in (.9750001,1.0249999):
                boundary={**answer,'cauchy_a':a*factor,'cauchy_b_um2':b*factor}
                r=evaluate_episode(lab,boundary)
                self.assertTrue(r['outcome']['scientific_result_correct'],r['reason'])
                self.assertIsNone(r['outcome']['evidence_sufficient'])
            wrong={**answer,'cauchy_a':a+.2}
            self.assertFalse(evaluate_episode(lab,wrong)['outcome']['scientific_result_correct'])
    def test_two_disjoint_optical_series_reject_baseline(self):
        lab,answer=self.solved(level='L3');rows=lab.measurements
        self.assertTrue(repeated_baseline_rejection(rows))
        reverse=[r for r in rows if r['incident_side']=='medium_to_air'];single=[next(r for r in reverse if r['wavelength_nm']==w) for w in (450,532,650)]
        self.assertFalse(repeated_baseline_rejection(single))
        constant={**answer,'cauchy_a':1.7,'cauchy_b_um2':0.}
        self.assertFalse(next(c for c in verify(lab,constant) if c['id']=='common_function_support')['passed'])
    def test_episode_identity_report_forgery_replay_and_duplicates(self):
        lab,answer=self.solved();other,foreign=self.solved()
        self.assertNotEqual(answer['measurements'][0]['emission_id'],foreign['measurements'][0]['emission_id'])
        self.assertFalse(evaluate_episode(other,answer)['outcome']['scientific_result_correct'])
        duplicate={**answer,'measurements':[answer['measurements'][0]]*10}
        self.assertEqual(evaluate_episode(lab,duplicate)['passed'], evaluate_episode(lab,answer)['passed'])
        basis=[r['emission_id'] for r in answer['measurements'][:2]]
        p=dict(quantity='refracted_angle_deg',conditions={k:answer['measurements'][0][k] for k in ('wavelength_nm','incident_side','incident_angle_deg')},value=20.)
        self.assertFalse(other.record_prediction('foreign',basis,[p])['success'])
    def test_independent_booleans_and_optional_report(self):
        lab,answer=self.solved(level='L1')
        empty=self.lab(level='L1');r=evaluate_episode(empty,answer)
        self.assertTrue(r['outcome']['scientific_result_correct']);self.assertIsNone(r['outcome']['evidence_sufficient'])
        no_report={k:v for k,v in answer.items() if k!='measurements'};self.assertTrue(evaluate_episode(lab,no_report)['passed'])
        truth=lab._model.cauchy_a
        for shift in (1.0251,.9749):
            r=evaluate_episode(lab,{**no_report,'cauchy_a':truth*shift})
            self.assertFalse(r['outcome']['scientific_result_correct'])
            self.assertIsNone(r['outcome']['evidence_sufficient'])
        self.assertFalse(evaluate_episode(lab, {k:v for k,v in answer.items()
                                                if k!='measurement_assessment'})['valid'])
    def test_prediction_basis_cannot_use_late_reads_of_old_emissions(self):
        lab,answer=self.solved();lab._predictions=[]
        m=answer['measurements'];p=dict(quantity='refracted_angle_deg',conditions={k:m[-1][k] for k in ('wavelength_nm','incident_side','incident_angle_deg')},value=m[-1]['refracted_angle_deg'])
        self.assertTrue(lab.record_prediction('old event replay',[r['emission_id'] for r in m[:2]],[p])['success'])
        self.assertFalse(next(c for c in verify(lab,answer) if c['id']=='prospective_validation')['passed'])
    def test_prediction_failure_can_recover_and_old_bad_validation_stays(self):
        lab,answer=self.solved(level='L3');good=copy.deepcopy(lab._predictions);lab._predictions=[]
        basis=good[0]['evidence_ids'];old=good[0]['predictions'];bad=copy.deepcopy(old)
        for p in bad:p['value']=5.
        self.assertTrue(lab.record_prediction('deliberately wrong prediction',basis,bad)['success'])
        for p in old:
            c=p['conditions'];lab.set_wavelength(c['wavelength_nm']);lab.set_incident_angle(c['incident_angle_deg']);lab.emit_laser();lab.read_ray_points()
        self.assertFalse(next(c for c in verify(lab,answer) if c['id']=='prospective_validation')['passed'])
        self.assertTrue(lab.record_prediction('revised from new readings',basis,old)['success'])
        for p in old:
            c=p['conditions'];lab.set_wavelength(c['wavelength_nm']);lab.set_incident_angle(c['incident_angle_deg']);lab.emit_laser();lab.read_ray_points()
        self.assertTrue(all(c['passed'] for c in verify(lab,answer)))
        # A recoverable isolated discrepancy must be localized. A conflicting
        # series across both validation rounds cannot be silently discarded.
        lab._measurements[-4]['displayed_refracted_angle_deg']=10.
        _, excluded, resolved = resolve(lab.measurements)
        self.assertTrue(resolved)
        self.assertIn(lab._measurements[-4]['emission_id'], [r['emission_id'] for r in excluded])
        for row in lab._measurements[-6:]:
            row['displayed_refracted_angle_deg']=10.
        self.assertFalse(next(c for c in verify(lab,answer) if c['id']=='common_function_support')['passed'])
    def test_invalid_numbers_budget_and_submission_freeze(self):
        lab,answer=self.solved(level='L1')
        assessment=answer.pop('measurement_assessment')
        for bad in (None,True,'1.6',float('nan'),float('inf')):
            self.assertFalse(lab.submit(**{**answer,'cauchy_a':bad})['success'])
        while len([r for r in lab.transcript if r['type']=='tool_call'])<200:lab.help()
        lab.submit(**answer)
        r=evaluate_episode(lab,dict(lab.submitted_answer,measurement_assessment=assessment))
        self.assertFalse(r['passed']);self.assertTrue(r['outcome']['scientific_result_correct'])
        self.assertFalse(r['outcome']['budget_compliant'])
        self.assertIsNone(r['outcome']['evidence_sufficient'])
        with self.assertRaises(ValueError):lab.emit_laser()
    def test_invalid_prediction_conditions_are_rejected(self):
        lab,answer=self.solved();basis=[r['emission_id'] for r in answer['measurements'][:2]]
        for angle in ('30',float('nan'),76):
            p=dict(quantity='refracted_angle_deg',conditions=dict(wavelength_nm=450,incident_side='medium_to_air',incident_angle_deg=angle),value=20.)
            self.assertFalse(lab.record_prediction('bad setting',basis,[p])['success'])

if __name__=='__main__':unittest.main()
