"""Task contract, public information and actual scientific state checks."""
import unittest
from tests.unit.research_pilot_cases import PilotContractCases
class SolidStateSpinelPreparationTests(PilotContractCases, unittest.TestCase):
    task_id='solid_state_spinel_preparation'
    def acquire(self,lab):return lab.assay_stock('mgo')
    def corrupt(self,lab,answer):lab.batches[answer['batch_id']]['spinel']=0.

    def unobserved_fixture(self,lab):
        from phybench.tasks.solid_state_spinel_preparation.model import MGO,ALUMINA
        bid=lab.mix_batch(1.3*MGO/(MGO+ALUMINA)/lab._model.active['mgo'],1.3*ALUMINA/(MGO+ALUMINA)/lab._model.active['alumina'])['observation']['batch_id']
        # Privileged developer fixture proves absence of acquisition/process gates.
        # Search a real heat path from private state, never fabricate the product.
        import math
        choices=[]
        for t in range(1000,1451,5):
            for dt in (.25,.5,1.,2.,3.,4.,5.,6.):
                for n in range(1,18):
                    total=dt*n
                    if total>16:continue
                    purity=-math.expm1(-lab._model.reaction_extent_clock(n*lab._model.rate(t)*dt,t))
                    area=lab._model.initial_surface_area/math.sqrt(1+total*lab._model.growth_scale*lab._model.thermal_factor(t,lab._model.growth_activation))
                    if purity>.985 and area>2.1:choices.append((n,total,t,dt))
        n,_,t,dt=min(choices)
        for i in range(n):
            if i:self.assertTrue(lab.grind(bid)['success'])
            self.assertTrue(lab.calcine(bid,t,dt)['success'])
        from phybench.tasks.solid_state_spinel_preparation.transfer import response_program
        import numpy as np
        temperatures=(1250.,1325.);inverse=[1/(t+273.15) for t in temperatures]
        kr=np.polyfit(inverse,[math.log(lab._model.rate(t)) for t in temperatures],1)
        br=np.polyfit(inverse,[math.log(max(1e-12,lab._model.barrier(t))) for t in temperatures],1)
        return dict(batch_id=bid,response_model=response_program(kr,br))
    def test_invalid_heating_does_not_change_product(self):
        lab=self.lab();lab.mix_batch(.3,.8);before=lab.truth()
        import copy
        before=copy.deepcopy(before)
        self.assertFalse(lab.calcine(0,1500,1.)['success'])
        self.assertEqual(before,lab.truth());self.assertEqual(lab.furnace_hours,0.)
