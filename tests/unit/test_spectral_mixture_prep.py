from tests.unit.outcome_cases import assert_outcome_case
"""Scientific invariants and adversarial evidence for two-component preparation."""
import copy
import tempfile
import unittest
from pathlib import Path
import numpy as np
from phybench.tasks.spectral_mixture_prep import robot_free as task
from phybench.tasks.spectral_mixture_prep.model import SpectralModel,RESPONSE,targets


class SpectralMixtureTests(unittest.TestCase):
    def setUp(self):
        self.directory=tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)

    def lab(self,seed=0,level='L1',visual=False):
        return (task.create_visual_lab if visual else task.create_lab)(seed=seed,difficulty=level,output_dir=Path(self.directory.name))

    def solved(self,level='L1'):
        lab=self.lab(level=level)
        task.reference_solve(lab)
        return lab,copy.deepcopy(lab.submitted_answer)

    def test_mass_balance_and_independent_product_aliquots(self):
        lab,_=self.solved('L3')
        removed=sum((s['amount'] for s in lab.samples if s['source']=='product'),np.zeros(2))
        doses=[r for r in lab._displayed if r['instrument']=='transfer_ml']
        original=sum((lab._model.stocks[:,0 if r['source']=='stock_a' else 1]*r['value'] for r in doses),np.zeros(2))
        np.testing.assert_allclose(lab.batch_amount+removed,original,atol=1e-10)
        self.assertGreaterEqual(lab.batch_volume,50)

    def test_all_hidden_stocks_have_feasible_positive_mixtures(self):
        for seed in range(300):
            for level in ('L1','L2','L3','L4'):
                model=SpectralModel(seed,level)
                v=np.linalg.solve(model.stocks,100*targets(seed))
                self.assertTrue(np.all(v>0))
                self.assertLess(sum(v),100)
                self.assertLess(np.linalg.cond(model.response),3)
                if level in ('L3','L4'):
                    self.assertGreater(model.stocks[1,0]/model.stocks[0,0],.18)
                    self.assertLess(model.stocks[1,0]/model.stocks[0,0],.30)
                    self.assertGreater(model.stocks[0,1]/model.stocks[1,1],.18)
                    self.assertLess(model.stocks[0,1]/model.stocks[1,1],.30)

    def test_outcome_corrupt_optional_report_is_ignored(self):
        assert_outcome_case(self, 'spectral_mixture_prep', 'corrupt_report')

    def test_outcome_no_hypothesis_order_gate_and_stale_product_batch(self):
        assert_outcome_case(self, 'spectral_mixture_prep', 'no_hypothesis')

    def test_outcome_no_report_public_batch_evidence_accepts_mixed_and_final_volume(self):
        assert_outcome_case(self, 'spectral_mixture_prep', 'no_report')

    def test_outcome_contract_has_no_evidence_gate(self):
        assert_outcome_case(self, 'spectral_mixture_prep', 'contract')

    def test_outcome_wrong_result_l3_rejects_one_clean_stock_assumption(self):
        assert_outcome_case(self, 'spectral_mixture_prep', 'wrong_result')

    def test_operations_validate_before_mutating_inventory(self):
        lab=self.lab()
        before=copy.deepcopy(lab.inventory)
        for value in (float('nan'),float('inf'),True,-1,100):
            self.assertFalse(lab.take_aliquot('stock_a',value)['success'])
        self.assertFalse(lab.take_aliquot('product',2.)['success'])
        self.assertEqual(before,lab.inventory)
        self.assertEqual(lab.samples,[])

    def test_display_formatter_retains_precision_and_sample_identity(self):
        from phybench.tasks.spectral_mixture_prep.assets import instrument_lines
        lines=instrument_lines({'sample_id':99,'instrument_records':[
            {'instrument':'absorbance','value':.123,'sample_id':2,'wavelength_nm':650}]})
        self.assertEqual(lines['photometer'],['0.123 AU','650 nm','Sample 2'])


if __name__=='__main__':
    unittest.main()
