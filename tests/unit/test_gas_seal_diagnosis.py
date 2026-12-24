"""Conservation, leak dynamics, repair history and non-bypass regressions."""
import copy
import math
import tempfile
import unittest
from pathlib import Path
import numpy as np
from phybench.tasks.gas_seal_diagnosis.model import GasModel,R,TEMPERATURE_K,AMBIENT_PA
from phybench.tasks.gas_seal_diagnosis.robot_free import GasLab, GasVisualLab
from phybench.tasks.gas_seal_diagnosis.reference_agent import reference_solve
from phybench.tasks.gas_seal_diagnosis.evaluator import evaluate_episode


class GasTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def lab(self,level='L1',visual=False):
        return (GasVisualLab if visual else GasLab)(seed=3,difficulty=level,output_dir=Path(self.tmp.name))

    def test_conservation_and_signed_exponential_exchange(self):
        m = GasModel(3,'L1'); m.k=0.; n = m.n
        m.advance(120,300)
        self.assertAlmostEqual(m.n,n)
        self.assertAlmostEqual(m.pressure(120)/m.pressure(160),160/120)
        m = GasModel(3,'L3'); p = m.pressure(160)
        decay = math.exp(-m.k*R*TEMPERATURE_K*60/(160e-6))
        expected = AMBIENT_PA+(p-AMBIENT_PA)*decay/(1+m.beta*abs(p-AMBIENT_PA)/AMBIENT_PA*(1-decay))
        m.advance(160,60)
        self.assertAlmostEqual(m.pressure(160),expected)
        m.n = AMBIENT_PA*.8*160e-6/(R*TEMPERATURE_K)
        old = m.n
        m.advance(160,60)
        self.assertGreater(m.n,old)
        self.assertLess(m.pressure(160),AMBIENT_PA)

    def test_dead_volume_and_repair_preserve_amount_history(self):
        lab = self.lab('L3'); lab.wait(0); lab.wait(60)
        n,history = lab._model.n,copy.deepcopy(lab._displayed)
        self.assertTrue(lab.replace_seal()['success'])
        self.assertEqual(lab._model.n,n)
        self.assertEqual(lab._displayed,history)
        self.assertGreater(lab._model.k,1e-12)
        self.assertTrue(lab.set_seal_compression(round(lab._model.optimal_compression,2))['success'])
        self.assertLessEqual(lab._model.k,1e-12)
        lab.set_volume(110)
        self.assertEqual(lab.volume,120)
        lab.start_validation()
        self.assertFalse(lab.replace_seal()['success'])
        self.assertFalse(lab.set_seal_compression(.5)['success'])


    def test_invalid_inputs_are_atomic(self):
        lab = self.lab()
        for value in (True,float('inf'),109,191):
            self.assertFalse(lab.set_volume(value)['success'])
            self.assertEqual(lab.volume,160)
        n = lab._model.n
        for value in (-1,.5,float('nan')):
            self.assertFalse(lab.wait(value)['success'])
            self.assertEqual(lab.elapsed,0)
            self.assertEqual(lab._model.n,n)
        lab.replace_seal()
        old = (lab.compression,lab._model.n,lab._model.k,lab.hold)
        for value in (True,float('nan'),-.01,1.01,.505):
            self.assertFalse(lab.set_seal_compression(value)['success'])
            self.assertEqual((lab.compression,lab._model.n,lab._model.k,lab.hold),old)

    def test_assembly_is_convex_and_preserves_gas(self):
        lab = self.lab('L3')
        lab.replace_seal()
        amount = lab._model.n
        for value in (.2,.5,.8):
            self.assertTrue(lab.set_seal_compression(value)['success'])
            self.assertEqual(lab._model.n,amount)
        opt = lab._model.optimal_compression
        self.assertAlmostEqual(lab._model.assembled_conductance(opt-.1),lab._model.assembled_conductance(opt+.1))
        self.assertGreater(lab._model.assembled_conductance(opt+.1),1e-12)




    def test_nonlinear_solution_semigroup_and_ambient_equilibrium(self):
        a,b = GasModel(4,'L3'),GasModel(4,'L3')
        a.advance(160,120); b.advance(160,60); b.advance(160,60)
        self.assertAlmostEqual(a.n,b.n,places=14)
        a.n = AMBIENT_PA*160e-6/(R*TEMPERATURE_K)
        initial = a.n; a.advance(160,300)
        self.assertAlmostEqual(a.n,initial,places=14)





if __name__=='__main__': unittest.main()
