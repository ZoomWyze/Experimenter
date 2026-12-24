"""Delivery boundaries and strict preparation submission regressions."""
import copy
import tempfile
import unittest
from pathlib import Path
from phybench.tasks.buffer_prep import robot_free as buffer
from phybench.robot_free.evidence_receipts import received


class PreparationAuditTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)

    def test_buffer_optional_report_types_do_not_block_product_submission(self):
        for value in ({},'',False,0):
            lab=buffer.create_lab(seed=0,output_dir=self.tmp.name);lab.prepare_beaker()
            self.assertTrue(lab.submit(0,measurements=value)['success'])
            self.assertEqual(lab.submitted_answer['measurements'],value)
            self.assertFalse(buffer.evaluate_episode(lab,lab.submitted_answer)['passed'])
        lab=buffer.create_lab(seed=0,output_dir=self.tmp.name);lab.prepare_beaker()
        for value in (True,'1.0',None,{}):
            before=copy.deepcopy(lab.beakers)
            self.assertFalse(lab.add_titrant(value)['success'])
            self.assertEqual(before,lab.beakers)

    def test_buffer_unseen_transient_does_not_require_invented_observation(self):
        lab=buffer.create_visual_lab(seed=0,difficulty='L2',output_dir=self.tmp.name)
        buffer.reference_solve(lab)
        bid,index=lab._model._transient_key;b=lab._beakers[bid];row=b['readings'][index-1]
        lab._evidence_receipts.discard((bid,row['sequence']))
        from phybench.tasks.buffer_prep.evidence import challenge_checks
        self.assertNotIn('isolated_ph_rechecked',[r['id'] for r in challenge_checks(lab)])

    def test_buffer_partial_views_wait_for_successful_model_consumption(self):
        lab=buffer.create_visual_lab(seed=0,output_dir=self.tmp.name);lab.prepare_beaker()
        key=(0,lab._current()['sequence'])
        def select(view):
            image={'view':view,'image_path':str(Path(self.tmp.name)/(view+'.png'))}
            args={'view':view};lab.on_capture_prepared('observe',args,image)
            lab.on_model_images_selected('observe',args,[image])
        select('burette');self.assertFalse(received(lab,key))
        lab.on_model_inputs_delivered();self.assertFalse(received(lab,key))
        select('ph_meter');self.assertFalse(received(lab,key))
        lab.on_model_inputs_delivered();self.assertTrue(received(lab,key))

    def test_newly_migrated_receipts_are_deferred_too(self):
        from phybench.tasks.acid_base_liquid_liquid_extraction.robot_free import create_visual_lab
        from phybench.tasks.batch_distillation_prep.robot_free import create_visual_lab as distill
        for factory,view in ((create_visual_lab,'assay'),(distill,'product')):
            lab=factory(seed=0,output_dir=self.tmp.name)
            if view=='assay':
                lab.set_ph(5.);lab.add_solvent(1.);lab.equilibrate(10);lab.assay_phase('organic')
            else:lab.take_sample('standard_000')
            key=lab._displayed[-1]['reading_id']
            image={'view':view,'image_path':str(Path(self.tmp.name)/(view+'.png'))}
            args={'view':view};lab.on_capture_prepared('observe',args,image)
            lab.on_model_images_selected('observe',args,[image])
            self.assertFalse(received(lab,key))
            lab.on_model_inputs_delivered();self.assertTrue(received(lab,key))

    def test_column_multichannel_image_receipts_and_science_without_evidence(self):
        from phybench.tasks.column_chromatography_prep import robot_free as api
        lab=api.create_visual_lab(seed=0,output_dir=self.tmp.name)
        lab.spot_sample();lab.develop_plate(0,.5)
        expected={r['reading_id'] for r in lab._displayed}
        lab.on_capture_succeeded('develop_plate',{}, {'view':'tlc_plate','image_path':'plate.png'})
        self.assertTrue(expected <= lab._evidence_receipts)
        api.reference_solve(lab)
        answer=copy.deepcopy(lab.submitted_answer);answer['measurements']=[]
        result=api.evaluate_episode(lab,answer)['outcome']
        self.assertTrue(result['scientific_result_correct'])
        self.assertIsNone(result['evidence_sufficient'])
        self.assertTrue(result['complete_task_success'])

    def test_enzyme_replayed_assay_receives_only_shown_event(self):
        from phybench.tasks.enzyme_fractionation_prep import robot_free as api
        lab=api.create_visual_lab(seed=0,difficulty='L2',output_dir=self.tmp.name)
        pilot=lab.aliquot('feed',.5)['observation']['batch_id']
        for bid in (pilot,'feed','feed'):
            sid=lab.take_sample(bid)['observation']['sample_id'];lab.assay(sid)
        self.assertEqual(len(lab.assays),3)
        first=lab.assays[1];last=lab.assays[2]
        lab.assay(first['sample'])
        lab.on_capture_succeeded('assay',{},dict(view='assay',image_path='old.png'))
        self.assertTrue(set(first['ids']) <= lab._evidence_receipts)
        self.assertFalse(set(last['ids']) & lab._evidence_receipts)

    def test_enzyme_science_without_report_and_predictions_as_evidence(self):
        from phybench.tasks.enzyme_fractionation_prep import robot_free as api
        lab=api.create_lab(seed=0,output_dir=self.tmp.name);api.reference_solve(lab)
        answer=copy.deepcopy(lab.submitted_answer);answer['measurements']=[]
        r=api.evaluate_episode(lab,answer)['outcome']
        self.assertTrue(r['scientific_result_correct']);self.assertIsNone(r['evidence_sufficient']);self.assertTrue(r['complete_task_success'])
        lab.lock={'predicted_purity':0}
        r=api.evaluate_episode(lab,lab.submitted_answer)['outcome']
        self.assertTrue(r['scientific_result_correct']);self.assertIsNone(r['evidence_sufficient']);self.assertTrue(r['complete_task_success'])

    def test_spectral_optional_report_and_image_delivery_boundaries(self):
        from phybench.tasks.spectral_mixture_prep import robot_free as api
        lab=api.create_visual_lab(seed=0,difficulty='L2',output_dir=self.tmp.name)
        for _ in range(lab._model._fault_position):
            s=lab.take_aliquot(lab._model._fault_source,2.)['observation']['sample_id']
            lab.fill_sample(s);lab.mix_sample(s)
            lab.measure_absorbance(s,lab._model._fault_wavelength)
        rid=lab._model.anomaly_id
        from phybench.tasks.spectral_mixture_prep.evidence import anomaly_check
        self.assertEqual(anomaly_check(lab),[])
        image=dict(view='spectrophotometer',image_path=str(Path(self.tmp.name)/'s.png'))
        lab.on_capture_prepared('observe',{},image);lab.on_model_images_selected('observe',{},[image])
        self.assertFalse(received(lab,rid));lab.on_model_inputs_delivered();self.assertTrue(received(lab,rid))
        self.assertFalse(anomaly_check(lab)[0]['passed'])
        # Correct diagnostic types and evidence delivery no longer control validity.
        self.assertTrue(lab.submit(0,measurements={},reasoning=False)['success'])


if __name__=='__main__':unittest.main()
