"""Record exact unittest IDs, interpreter, selector, status and constructed levels."""
import argparse
import contextlib
import json
import os
from pathlib import Path
import sys
import time
import unittest

DEFAULT_MODULES = [
    'tests.unit.test_diagnosis_third_two_result_only',
    'tests.unit.test_diagnosis_third_two_entrypoints',
    'tests.unit.test_ph_meter_fault', 'tests.unit.test_ph_audit',
    'tests.unit.test_rc_circuit_fault', 'tests.unit.test_rc_audit',
    'tests.unit.test_diagnosis_consumers',
    'tests.unit.test_task_conformance','tests.unit.test_level_blind',
    'tests.unit.test_numerical_isolation.NumericalBrokerTests',
    'tests.unit.test_diagnosis_first_two_result_only',
    'tests.unit.test_diagnosis_next_two_result_only',
    'tests.unit.test_adversarial_controls.VisualCopyIsNotARepeatTests.test_ph_optional_copied_report_does_not_control_success',
]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--modules',nargs='+',default=DEFAULT_MODULES)
    parser.add_argument('--name',default='tests')
    args=parser.parse_args()
    batch=Path(os.environ.get('DIAGNOSIS_AUDIT_OUTPUT','runs/experiment-audit-20261124-diagnosis-third-two'))
    batch.mkdir(parents=True,exist_ok=True)
    os.environ['PHYBENCH_CONFORMANCE_TASKS']='ph_meter_fault,rc_circuit_fault'
    os.environ.setdefault('PHYBENCH_STUDIO_ACCESS_TOKEN','test-token-'+'x'*32)
    from phybench.robot_free.measured_lab import MeasuredLab
    original=MeasuredLab.__init__
    coverage=[]
    def recording(self,*a,**kw):
        original(self,*a,**kw)
        coverage.append(dict(task=self.task_id,level=self.difficulty,visual=self.visual_only,seed=self.seed))
    MeasuredLab.__init__=recording
    suite=unittest.defaultTestLoader.loadTestsFromNames(args.modules)
    def flatten(node):
        for item in node:
            if isinstance(item,unittest.TestSuite):yield from flatten(item)
            else:yield item.id()
    ids=list(flatten(suite))
    invocation=dict(argv=sys.argv,cwd=str(Path.cwd()),interpreter=sys.executable,
                    python=sys.version,selector=os.environ['PHYBENCH_CONFORMANCE_TASKS'],
                    modules=args.modules,test_ids=ids,unique_test_count=len(set(ids)),started_unix=time.time())
    (batch/(args.name+'-invocation.json')).write_text(json.dumps(invocation,indent=2),encoding='utf8')
    with (batch/(args.name+'.log')).open('w',encoding='utf8') as stream, contextlib.redirect_stdout(stream), contextlib.redirect_stderr(stream):
        result=unittest.TextTestRunner(stream=stream,verbosity=2).run(suite)
    invocation.update(elapsed_seconds=time.time()-invocation['started_unix'],tests_run=result.testsRun,
                      failures=[(t.id(),error) for t,error in result.failures],
                      errors=[(t.id(),error) for t,error in result.errors],
                      skips=[(t.id(),reason) for t,reason in result.skipped],exit_code=0 if result.wasSuccessful() else 1)
    (batch/(args.name+'-invocation.json')).write_text(json.dumps(invocation,indent=2),encoding='utf8')
    (batch/(args.name+'-coverage.json')).write_text(json.dumps(coverage,indent=2),encoding='utf8')
    print(json.dumps({k:invocation[k] for k in ('tests_run','unique_test_count','elapsed_seconds','exit_code')}),flush=True)
    if not result.wasSuccessful():
        print((batch/(args.name+'.log')).read_text(encoding='utf8')[-12000:])
    return invocation['exit_code']

if __name__=='__main__':raise SystemExit(main())
