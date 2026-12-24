"""Meaningful boundary and audit checker rejection tests."""
import copy
import importlib
import sys
import tempfile
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/evaluation'))
from six_pilot_audit.doc_checks import sections, table, check_links
from six_audit_artifacts import row_from_episode, run_episode, read, write, summary
from six_pilot_audit.delivery import inspect_records, compare_episodes


class AuditDeliveryRepairs(unittest.TestCase):
    def test_huge_integer_is_not_finite(self):
        from phybench.core.scoring import finite
        self.assertFalse(finite(10**400))
        self.assertFalse(finite(-10**400))

    def test_public_optical_submit_and_predictions_reject_huge_numbers(self):
        from phybench.core.prospective import validate_fields
        with tempfile.TemporaryDirectory() as tmp:
            api=importlib.import_module('phybench.tasks.refraction.robot_free')
            for value in (10**400, -10**400):
                lab=api.create_lab(seed=0,difficulty='L1',output_dir=Path(tmp)/str(value>0))
                reply=lab.submit(cauchy_a=value,cauchy_b_um2=0.)
                self.assertFalse(reply['success']); self.assertIsNone(lab.submitted_answer)
                for angle in (35.,55.):
                    lab.set_incident_angle(angle_deg=angle)
                    lab.emit_laser()
                    lab.read_ray_points()
                ids=[e['id'] for e in lab.evidence_events()]
                reply=lab.record_prediction(statement='Independent condition',evidence_ids=ids,
                    predictions=[dict(quantity='refracted_angle_deg',conditions=dict(wavelength_nm=450,
                                incident_side='air_to_medium',incident_angle_deg=65.),value=value)])
                self.assertFalse(reply['success']); self.assertFalse(getattr(lab,'_predictions',[]))
                with self.assertRaises(ValueError):
                    validate_fields(dict(quantity='x',conditions={'t':value},value=0.),'x',('t',))

    def test_optional_composition_reports_do_not_change_final_scientific_result(self):
        with tempfile.TemporaryDirectory() as tmp:
            for task,field,bad in [('buffer_prep','final_ph',True),
                    ('spectral_mixture_prep','stock_a_mm',[1,'2']),
                    ('spectral_mixture_prep','product_a_mm',10**400)]:
                api=importlib.import_module(f'phybench.tasks.{task}.robot_free')
                lab=api.create_lab(seed=0,difficulty='L1',output_dir=Path(tmp)/task/field)
                api.reference_solve(lab)
                baseline=api.evaluate_episode(lab,lab.submitted_answer)
                answer=copy.deepcopy(lab.submitted_answer); answer[field]=bad
                result=api.evaluate_episode(lab,answer)
                self.assertTrue(result['valid'],result['reason'])
                self.assertEqual(result['outcome']['checks'],baseline['outcome']['checks'])
                self.assertEqual(result['passed'],baseline['passed'])

    def test_optional_notes_do_not_control_result_only_acceptance(self):
        with tempfile.TemporaryDirectory() as tmp:
            for task in ('buffer_prep','spectral_mixture_prep','refraction','ph_meter_fault'):
                api=importlib.import_module(f'phybench.tasks.{task}.robot_free')
                lab=api.create_lab(seed=0,difficulty='L1',output_dir=Path(tmp)/task)
                api.reference_solve(lab)
                answer=copy.deepcopy(lab.submitted_answer)
                before=api.evaluate_episode(lab,answer)
                answer['reasoning']='deliberately incorrect optional note'
                answer['measurements']=[{'instrument':'unknown','value':-999999}]
                after=api.evaluate_episode(lab,answer)
                with self.subTest(task=task):
                    self.assertTrue(before['passed'],before['reason'])
                    self.assertTrue(after['passed'],after['reason'])
                    self.assertIsNone(after['outcome']['evidence_sufficient'])
                    self.assertEqual(after['outcome']['checks'],before['outcome']['checks'])

    def test_summary_is_derived_from_primary_result(self):
        with tempfile.TemporaryDirectory() as tmp:
            original=run_episode(tmp,'ph_meter_fault','L1','numeric',0)
            key=('ph_meter_fault','L1','numeric',0)
            forged=copy.deepcopy(original); forged['passed']=False
            write(Path(tmp)/'summary.json',summary([forged]))
            self.assertTrue(inspect_records(Path(tmp),[key])[1])
            folder=Path(tmp)/original['episode']; result=read(folder/'result.json')
            result['passed']=False; write(folder/'result.json',result)
            self.assertNotEqual(original['artifacts'],row_from_episode(tmp,'ph_meter_fault','L1','numeric',0)['artifacts'])
            # Even a consistently rewritten summary/hash cannot forge reevaluation.
            write(Path(tmp)/'summary.json',summary([row_from_episode(tmp,*key)]))
            self.assertFalse(inspect_records(Path(tmp),[key])[1])
            fresh=Path(tmp)/'replay'; replay=run_episode(fresh,*key)
            self.assertIn('result.json',compare_episodes(folder,fresh/replay['episode']))

    def test_links_reject_missing_anchor(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'README.md'; p.write_text('# Title\n[x](#missing)\n[y](#title)\n',encoding='utf-8')
            links=check_links(p)
            self.assertFalse(links[0]['anchor_valid']); self.assertTrue(links[1]['anchor_valid'])


if __name__=='__main__': unittest.main()
