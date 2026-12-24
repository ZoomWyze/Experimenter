"""Common request budget admission applies to each formal runner."""
import unittest

from tools.evaluation.run_scope import validate_output_budget


class OutputBudgetTests(unittest.TestCase):
    def test_current_formal_budgets(self):
        validate_output_budget(8192)
        validate_output_budget(8192, visual_reader=8192)
        for decision, reader in ((4096, 8192), (8192, 4096), (8192, None), (True, 8192)):
            with self.subTest(decision=decision, reader=reader), self.assertRaises(ValueError):
                validate_output_budget(decision, visual_reader=reader)

    def test_development_and_historical_contracts_remain_readable(self):
        validate_output_budget(4096, development=True)
        validate_output_budget(4096, visual_reader=4096, historical=True)
