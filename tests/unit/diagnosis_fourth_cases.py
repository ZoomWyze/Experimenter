"""Current result-only thermal cases for mixed legacy regression suites."""
import tempfile,copy
from phybench.tasks.calorimeter_fault_diagnosis import robot_free as api
from tests.unit.test_diagnosis_fourth_two_result_only import answer_for,restore
from tests.unit.current_contract_fixtures import evaluate_fixture

def calorimeter_case(test,case):
    with tempfile.TemporaryDirectory() as d:
        lab=api.create_lab(seed=3,output_dir=d,difficulty='L4');a=answer_for(lab);restore(lab)
        test.assertTrue(evaluate_fixture(lab,a)['passed'])
        if case=='wrong':
            bad=copy.deepcopy(a);bad['cup_heat_capacity_j_k']*=1.18
            test.assertFalse(evaluate_fixture(lab,bad)['passed'])
            lab.tau=30;test.assertFalse(evaluate_fixture(lab,a)['passed'])
        elif case=='public':
            test.assertNotIn('evidence_requirements',lab.public_setup())
            test.assertNotIn('minimum',lab.public_setup()['submission'])
        else:
            lab.records=[];lab._displayed=[];a['measurements']={'missing':'every bath and heating point'}
            r=evaluate_fixture(lab,a);test.assertTrue(r['passed']);test.assertIsNone(r['outcome']['evidence_sufficient'])
