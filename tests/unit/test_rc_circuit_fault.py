from tests.unit.outcome_cases import assert_outcome_case
"""RC analytic invariants, repair controls and final-state requirements."""
import copy
import math
import tempfile
import unittest
from pathlib import Path
from phybench.tasks.rc_circuit_fault import robot_free as task
from phybench.tasks.rc_circuit_fault.model import RCModel,METER_OHM


class RCCircuitTests(unittest.TestCase):
    def setUp(self):
        self.directory=tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)

    def lab(self,seed=0,level='L1',visual=False):
        return (task.create_visual_lab if visual else task.create_lab)(seed=seed,difficulty=level,output_dir=Path(self.directory.name))

    def solved(self,level='L1',seed=0):
        lab=self.lab(seed=seed,level=level)
        task.reference_solve(lab)
        return lab,copy.deepcopy(lab.submitted_answer)

    def test_response_obeys_node_current_balance_and_meter_loading(self):
        model=RCModel(2,'L3')
        model.leak_ohm=20000.;model.q=0.
        model.c=.001
        r=10000.
        steady=3/(1+r/model.leak_ohm+r/METER_OHM)
        self.assertAlmostEqual(model.response(r,3,0,1000),steady,places=9)
        t=7.
        dt=.0001
        v=model.response(r,3,0,t)
        derivative=(model.response(r,3,0,t+dt)-model.response(r,3,0,t-dt))/(2*dt)
        self.assertAlmostEqual(model.c*derivative,(3-v)/r-v/model.leak_ohm-v/METER_OHM,places=10)
        self.assertLess(model.response(r,0,2,10),2)

    def test_single_time_constant_cannot_separate_resistance_and_capacitance(self):
        model=RCModel(1,'L1');model.q=0.
        model.leak_ohm=1e30
        first=model.response(10000.,3,0,5.)
        model.c*=.5
        second=model.response(20000.,3,0,5.)
        self.assertLess(abs(first-second),.003)
        self.assertNotEqual(round(10000.),round(20000.))

    def test_outcome_corrupt_report_optional_curves_and_reports_do_not_control_success(self):
        assert_outcome_case(self, 'rc_circuit_fault', 'corrupt_report')

    def test_outcome_contract_final_result_contract(self):
        assert_outcome_case(self, 'rc_circuit_fault', 'contract')

    def test_outcome_no_report_no_validation_acquisition_required(self):
        assert_outcome_case(self, 'rc_circuit_fault', 'no_report')

    def test_outcome_no_report_no_report_required(self):
        assert_outcome_case(self, 'rc_circuit_fault', 'no_report')

    def test_outcome_contract_l3_nonlinear_fault_is_identified_and_repaired(self):
        assert_outcome_case(self, 'rc_circuit_fault', 'contract')

    def test_invalid_wait_is_transactional_and_observation_is_not_resampling(self):
        lab=self.lab(visual=True)
        self.assertFalse(lab.wait(1)['success'])
        lab.start_cycle('charge')
        before=copy.deepcopy(lab.scene_state())
        self.assertFalse(lab.wait(float('nan'))['success'])
        lab.observe('voltmeter')
        self.assertEqual(before,lab.scene_state())
        result=lab.wait(5)
        self.assertTrue(all('value' not in r for r in result['observation']['readings']))

    def test_display_map_has_voltage_time_and_reference_resistance(self):
        from phybench.tasks.rc_circuit_fault.assets import instrument_lines
        lines=instrument_lines({'instrument_records':[
            {'instrument':'capacitor_v','value':1.234},{'instrument':'supply_v','value':3.001},
            {'instrument':'elapsed_s','value':5.5},{'instrument':'resistance_ohm','value':22000,'selection':'reference'}]})
        self.assertEqual(lines['voltmeter'],['C 1.234 V','Supply 3.001 V','Time 5.5 s'])
        self.assertEqual(lines['resistance'],['22000 ohm','reference'])


if __name__=='__main__':
    unittest.main()
