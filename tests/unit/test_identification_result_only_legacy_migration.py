"""Migration coverage for the 28 identification result-only contracts."""
import unittest

from tests.unit.identification_contract_cases import contract_case
from tools.evaluation.audit_identification_result_only import tasks


def make(scenario, task):
    def test(self):
        contract_case(self, task, scenario)
    return test


class IdentificationResultOnlyLegacyMigrationTests(unittest.TestCase):
    pass


for _task in tasks():
    for _scenario in ('report', 'prediction', 'receipt', 'review', 'science', 'validity'):
        setattr(IdentificationResultOnlyLegacyMigrationTests,
                f'test_{_task.id}_{_scenario}', make(_scenario, _task.id))
