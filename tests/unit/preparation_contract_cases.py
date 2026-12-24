"""Adversarial scientific checks shared only by the two replacement preparations."""
import copy
import importlib
import random
import tempfile
from pathlib import Path


class PreparationContractCases:
    def test_display_artifact_is_sticky_for_the_same_specimen(self):
        from phybench.tasks.preparation_evidence import DisplayFault
        fault = DisplayFault(0, True, ('assay',))
        for specimen in range(2):
            original = fault.value('assay', specimen, 'same condition', .2, .08)
            self.assertEqual(original, fault.value('assay', specimen, 'same condition', .2, .08))
        self.assertEqual(fault.count, 2)
        self.assertEqual(sum(v[1] for v in fault.cache.values()), 1)

    def test_solvent_budget_rejection_does_not_consume_material(self):
        if self.task_id.startswith('protein'):
            self.skipTest('solid separation solvent budget only')
        lab = self.lab()
        b = lab.load_batch(.1, 'methanol')['observation']['batch_id']
        before = copy.deepcopy((lab.truth(), lab.batches))
        self.assertFalse(lab.add_solvent(b, 18.01)['success'])
        self.assertEqual(before, (lab.truth(), lab.batches))

    def test_feedback_ablation_retains_measurements_but_can_fail_product(self):
        lab = self.lab(seed=0)
        self.module.reference_solve(lab, ignore_feedback=True)
        result = self.module.evaluate_episode(lab, lab.submitted_answer)
        self.assertTrue(lab.submitted_answer['measurements'])
        self.assertIn('product_quality', result['details'])
        self.assertFalse(result['passed'])

    def test_all_fault_sources_and_positions_are_resolvable(self):
        seen = set()
        for seed in range(40):
            lab = self.lab(seed, 'L2')
            key = (lab._fault.source, lab._fault.position)
            if key in seen:
                continue
            seen.add(key)
            self.module.reference_solve(lab)
            result = self.module.evaluate_episode(lab, lab.submitted_answer)
            self.assertTrue(result['passed'], (seed, key, result['failed_gates']))
            matched = {r['reading_id'] for r in lab.submitted_answer['measurements']}
            self.assertTrue(lab._fault.resolved(matched))
        self.assertEqual(len(seen), 6)

    def test_three_physical_quality_results_inside_acceptance(self):
        values = []
        for index in range(3):
            lab = self.lab()
            if self.task_id.startswith('protein'):
                original = lab.dispense_stock
                factor = (1., 1.01, 1.025)[index]
                lab.dispense_stock = lambda volume_ul: original(volume_ul=volume_ul*factor)
            else:
                original = lab.load_batch
                mass = (1.50, 1.60, 1.70)[index]
                scale = [1.]
                def load(feed_mass_g, solvent):
                    scale[0] = mass/feed_mass_g if feed_mass_g > .2 else 1.
                    return original(feed_mass_g=feed_mass_g*scale[0], solvent=solvent)
                lab.load_batch = load
                add, wash = lab.add_solvent, lab.wash_crystals
                lab.add_solvent = lambda batch_id, volume_ml: add(batch_id, volume_ml*scale[0])
                lab.wash_crystals = lambda batch_id, volume_ml: wash(batch_id, volume_ml*scale[0])
            self.module.reference_solve(lab)
            result = self.module.evaluate_episode(lab, lab.submitted_answer)
            self.assertTrue(result['passed'], result['reason'])
            values.append(result['score'] if result.get('evaluation_protocol')=='scientific-outcome-v1' else result['score_components']['parameter_accuracy'])
        if result.get('evaluation_protocol')=='scientific-outcome-v1':self.assertEqual(values,[1.,1.,1.])
        else:
            self.assertEqual(len(set(values)), 3, values)
            self.assertTrue(values == sorted(values) or values == sorted(values, reverse=True), values)

    @classmethod
    def setUpClass(cls):
        cls.module = importlib.import_module('phybench.tasks.' + cls.task_id + '.robot_free')
        cls.directory = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.directory.cleanup)
        cls.solved = {}
        for level in ('L1','L2','L3'):
            lab = cls.module.create_lab(seed=0,output_dir=Path(cls.directory.name),difficulty=level)
            cls.module.reference_solve(lab)
            cls.solved[level] = lab

    def lab(self, seed=0, level='L1'):
        return self.module.create_lab(seed=seed,output_dir=Path(self.directory.name),difficulty=level)

    def test_every_submitted_key_reading_is_necessary(self):
        for level, lab in self.solved.items():
            baseline = self.module.evaluate_episode(lab,lab.submitted_answer)
            self.assertTrue(baseline['passed'])
            for index, row in enumerate(lab.submitted_answer['measurements']):
                # Not every redundant measurement is mandatory, but every wrong reading
                # must reduce matched evidence. The public 80% gate permits a redundant
                # wrong row when all mandatory scientific evidence still survives.
                answer = copy.deepcopy(lab.submitted_answer)
                answer['measurements'][index]['value'] += 10
                result = self.module.evaluate_episode(lab,answer)
                instrument = row['instrument']
                self.assertEqual(result['details']['readings'][instrument]['within_gate'],
                                 baseline['details']['readings'][instrument]['within_gate']-1,(level,row))
            answer = copy.deepcopy(lab.submitted_answer)
            for row in answer['measurements']:
                row['value'] += 10
            self.assertFalse(self.module.evaluate_episode(lab,answer)['passed'])

    def test_missing_final_evidence_cannot_pass(self):
        lab = self.solved['L1']
        answer = copy.deepcopy(lab.submitted_answer)
        instrument = 'absorbance_595' if self.task_id.startswith('protein') else 'purity_fraction'
        answer['measurements'] = [r for r in answer['measurements'] if r['instrument'] != instrument]
        self.assertFalse(self.module.evaluate_episode(lab,answer)['passed'])

    def test_l2_requires_the_original_suspect_reading(self):
        lab = self.solved['L2']
        answer = copy.deepcopy(lab.submitted_answer)
        bad_ids = {r[0] for r in lab._fault.records if r[-1]}
        answer['measurements'] = [r for r in answer['measurements'] if r['reading_id'] not in bad_ids]
        self.assertFalse(self.module.evaluate_episode(lab,answer)['passed'])

    def test_no_hypothesis_and_bad_physical_product_fail_separately(self):
        lab = self.lab()
        lab.state_hypothesis = lambda **kwargs: {'success':True,'observation':{}}
        self.module.reference_solve(lab)
        result=self.module.evaluate_episode(lab,lab.submitted_answer)
        self.assertEqual(result['passed'],result.get('evaluation_protocol')=='scientific-outcome-v1')
        lab = self.lab()
        if self.task_id.startswith('protein'):
            original = lab.dispense_stock
            lab.dispense_stock = lambda volume_ul: original(volume_ul=volume_ul*.8)
        else:
            original = lab.load_batch
            lab.load_batch = lambda feed_mass_g,solvent: original(feed_mass_g=1.0 if feed_mass_g>.2 else feed_mass_g,solvent=solvent)
        self.module.reference_solve(lab)
        self.assertFalse(self.module.evaluate_episode(lab,lab.submitted_answer)['passed'])

    def test_invalid_numeric_input_preserves_material(self):
        for bad in (True,False,float('nan'),float('inf'),-1,1e9):
            lab = self.lab()
            before = copy.deepcopy(lab.truth())
            result = lab.dispense_stock(bad) if self.task_id.startswith('protein') else lab.load_batch(bad,'methanol')
            self.assertFalse(result['success'])
            self.assertEqual(before,lab.truth())

    def test_l1_l2_same_physics_l3_persistent_change(self):
        for seed in range(20):
            a,b,c = [self.lab(seed,level) for level in ('L1','L2','L3')]
            self.assertEqual(vars(a._model),vars(b._model))
            self.assertEqual(a.public_setup(),c.public_setup())
            self.assertNotEqual(vars(a._model),vars(c._model))

    def test_visual_readings_are_not_numerical_tool_results(self):
        lab = self.module.create_visual_lab(seed=0,output_dir=Path(self.directory.name),difficulty='L2')
        if self.task_id.startswith('protein'):
            result = lab.dispense_water_check(100)
        else:
            p = lab.prepare_probe('methanol')['observation']['probe_id']
            s = lab.take_saturated_sample(p)['observation']['residue_id']
            lab.evaporate_sample(s)
            result = lab.weigh_sample(s)
        self.assertTrue(result['success'])
        for row in result['observation']['readings']:
            self.assertNotIn('value',row)
            self.assertIn('reading_id',row)

    def test_300_seed_random_and_textbook_forgeries_per_level(self):
        for level in ('L1','L2','L3'):
            for seed in range(300):
                lab = self.lab(seed,level)
                rng = random.Random(seed)
                rows = [{'reading_id':'0','instrument':name,'unit':unit,'value':rng.random()*10}
                        for name,unit in lab.measurement_units.items()]
                for evidence in (rows,[]):
                    answer = {'measurements':evidence,'reasoning':'A nominal textbook preparation meets the target.','batch_id':0}
                    self.assertFalse(self.module.evaluate_episode(lab,answer)['passed'],(level,seed))

    def test_sampling_conserves_material_and_stale_mass_is_rejected(self):
        lab = self.solved['L1']
        if self.task_id.startswith('protein'):
            added_protein = sum(t['protein_mg'] for t in lab.tubes if t['source']=='product')
            self.assertAlmostEqual(lab.protein+added_protein,2.,delta=.003)
            self.assertLess(lab.volume,lab.final_mix_volume)
        else:
            for b in lab.batches:
                samples = [s for s in lab.samples if s['batch_id']==b['id']]
                self.assertAlmostEqual(b['target']+b['waste_target']+sum(s['target'] for s in samples),b['feed_mass']*lab._model.target_fraction)
                self.assertAlmostEqual(b['impurity']+b['waste_impurity']+sum(s['impurity'] for s in samples),b['feed_mass']*(1-lab._model.target_fraction))
            answer = copy.deepcopy(lab.submitted_answer)
            last_id = lab.batches[answer['batch_id']]['product_readings'][-1]
            answer['measurements'] = [r for r in answer['measurements'] if r['reading_id']!=last_id]
            self.assertFalse(self.module.evaluate_episode(lab,answer)['passed'])

    def test_paired_assay_and_temperature_evidence(self):
        lab = copy.deepcopy(self.solved['L1'])
        if self.task_id.startswith('protein'):
            alternate = self.lab()
            self.module.reference_solve(alternate, route='spike')
            self.assertTrue(self.module.evaluate_episode(alternate,alternate.submitted_answer)['passed'])
            answer = copy.deepcopy(alternate.submitted_answer)
            spike_ids = {rid for t in alternate.tubes if t['spike_ul'] for rid in t['assays']}
            answer['measurements'] = [r for r in answer['measurements'] if r['reading_id'] not in spike_ids]
            self.assertFalse(self.module.evaluate_episode(alternate,answer)['passed'])
        else:
            answer = copy.deepcopy(lab.submitted_answer)
            answer['measurements'] = [r for r in answer['measurements'] if r['instrument'] != 'temperature_c']
            self.assertFalse(self.module.evaluate_episode(lab,answer)['passed'])
            final = [s for s in lab.samples if s['batch_id'] == lab.submitted_answer['batch_id']]
            self.assertEqual(len(final),2)
            for sample in final:
                self.assertEqual(sample['chromatography_portion_g'],0)
                self.assertEqual(sample['melting_portion_g'],0)
                self.assertIsNotNone(sample['purity_result'])
                self.assertIsNotNone(sample['melting_result'])
