"""Scientific gradient invariants, not a prescribed candidate procedure."""
import copy
import math
import tempfile
import unittest
import numpy as np
from phybench.tasks.solid_state_spinel_preparation.model import SolidModel
from phybench.tasks.solid_state_spinel_preparation.robot_free import create_lab
from phybench.tasks.bell_correlation_identification.robot_free import create_lab as bell_lab


class PilotDifficultyGradientTests(unittest.TestCase):
    def test_solid_l3_never_outreacts_l1_at_identical_thermal_dose(self):
        rng=np.random.default_rng(20261203)
        for seed in range(40):
            low,high=SolidModel(seed,'L1'),SolidModel(seed,'L3')
            self.assertEqual(low.scale,high.scale)
            self.assertEqual(low.growth_scale,high.growth_scale)
            for dose in np.r_[0,np.geomspace(.001,200,30)]:
                self.assertLessEqual(high.reaction_extent_clock(float(dose)),low.reaction_extent_clock(float(dose)))
            b1=dict(mgo=.4,alumina=1.,spinel=0.,volatiles=.1,clock=0.,growth_dose=0.);b3=copy.deepcopy(b1)
            for _ in range(12):
                temperature=float(rng.uniform(1000,1450));hours=float(rng.uniform(.25,1.))
                low.advance(b1,temperature,hours);high.advance(b3,temperature,hours)
                self.assertLessEqual(b3['spinel'],b1['spinel']+1e-12)
                self.assertEqual(b3['growth_dose'],b1['growth_dose'])

    def test_grinding_cannot_reset_intragrain_reaction_or_boost_conversion(self):
        with tempfile.TemporaryDirectory() as tmp:
            for level in ('L1','L3'):
                labs=[create_lab(seed=7,difficulty=level,output_dir=tmp) for _ in range(2)]
                for lab in labs:lab.mix_batch(.4,1.)
                labs[0].calcine(0,1325,4.)
                for _ in range(16):
                    before=labs[1].batches[0]['clock'];labs[1].grind(0)
                    self.assertEqual(before,labs[1].batches[0]['clock'])
                    labs[1].calcine(0,1325,.25)
                for lab in labs:
                    b=lab.batches[0];b['phase_fraction']=b['spinel']/sum(b[k] for k in ('mgo','alumina','spinel'))
                self.assertAlmostEqual(labs[0].batches[0]['phase_fraction'],labs[1].batches[0]['phase_fraction'],places=12)
                self.assertAlmostEqual(labs[0]._model.surface_area(labs[0].batches[0]),labs[1]._model.surface_area(labs[1].batches[0]),places=12)

    def test_bell_counter_fault_never_makes_negative_counts_and_scales_with_exposure(self):
        with tempfile.TemporaryDirectory() as tmp:
            for seed in range(40):
                for exposure in (1,10,30):
                    lab=bell_lab(seed=seed,difficulty='L4',output_dir=tmp)
                    for _ in range(6):
                        reply=lab.acquire(exposure)
                        self.assertTrue(all(r['value']>=0 and r['value'].is_integer() for r in reply['observation']['readings']))
                    targets=lab.private_measurement_targets();self.assertEqual(len(targets),1)
                    row=next(r for r in lab._displayed if r['reading_id']==targets[0]['observation']['reading_id'])
                    nominal=float(lab._model.counts(0,0,exposure)[0])
                    self.assertLessEqual(abs(row['value']-nominal),.18*nominal+.5)

    def test_sparse_errors_continue_after_calibration_without_clustering(self):
        import importlib
        operations={'bell_correlation_identification':('acquire',{'exposure_s':30}),
                    'solid_state_spinel_preparation':('assay_stock',{'stock':'mgo'}),
                    'battery_polarization_diagnosis':('measure_ocv',{})}
        with tempfile.TemporaryDirectory() as tmp:
            for task,(operation,args) in operations.items():
                api=importlib.import_module('phybench.tasks.'+task+'.robot_free')
                for seed in range(20):
                    labs=[api.create_lab(seed=seed,difficulty=level,output_dir=tmp) for level in ('L1','L2','L3','L4')]
                    for _ in range(40):
                        for lab in labs:getattr(lab,operation)(**args)
                    for a,b in ((labs[0],labs[1]),(labs[2],labs[3])):
                        self.assertEqual(a.truth(),b.truth())
                        self.assertEqual(len(a.private_measurement_targets()),0)
                        bad=b.private_measurement_targets();self.assertGreater(len(bad),1)
                        event_indices=[int(next(row['event_id'][1:] for row in b._displayed if row['reading_id']==target['observation']['reading_id'])) for target in bad]
                        self.assertGreater(max(event_indices),5)
                        self.assertTrue(all(y-x>=7 for x,y in zip(event_indices,event_indices[1:])))
                        before=copy.deepcopy(b.scene_state());b.read_instruments();b.observe(view='meter')
                        self.assertEqual(before,b.scene_state())
