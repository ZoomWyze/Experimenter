"""CPU-only P0 regression evidence; no external provider or GPU."""
import argparse, contextlib, importlib, json, os, platform, sys, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/'src'),str(ROOT),str(ROOT/'tests/unit')]
p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--linux',action='store_true');a=p.parse_args()
a.output.mkdir(parents=True,exist_ok=False)
from phybench.tasks import BUILTIN_TASKS
preparation=[t.id for t in BUILTIN_TASKS.values() if t.metadata.get('task_type')=='preparation']
scope=[dict(task=t,levels=BUILTIN_TASKS.get(t).metadata['difficulties']) for t in preparation]
modules=['test_numerical_isolation'] if a.linux else ['test_p0_readiness','test_studio_benchmark_runner','test_release_preparation','test_formal_benchmark_identity']
suite=unittest.TestSuite()
for name in modules:
    module=importlib.import_module(name)
    if a.linux:module.ROBOT_FREE_PLUGINS={t:module.ROBOT_FREE_PLUGINS[t] for t in preparation}
    suite.addTests(unittest.defaultTestLoader.loadTestsFromModule(module))
if not a.linux:
    module=importlib.import_module('test_numerical_model_agent')
    suite.addTest(module.NumericalModelTests('test_stopped_model_is_invalid_and_keeps_audit'))
    module=importlib.import_module('test_benchmark_opening')
    for name in ('test_http_default_fixed_opening_and_followup_rejection','test_provider_failure_cannot_reopen_benchmark'):
        suite.addTest(module.BenchmarkOpeningTests(name))
class Result(unittest.TextTestResult):
    def startTest(self,test):
        ids.append(test.id());super().startTest(test)
ids=[]
with (a.output/'tests.log').open('w',encoding='utf8') as stream:
    with contextlib.redirect_stdout(stream), contextlib.redirect_stderr(stream):
        result=unittest.TextTestRunner(stream=stream,verbosity=2,resultclass=Result).run(suite)
record=dict(command=[sys.executable,*sys.argv],cwd=str(Path.cwd()),python=sys.version,platform=platform.platform(),scope=scope,
    test_ids=ids,unique_tests=len(set(ids)),tests_run=result.testsRun,failures=len(result.failures),errors=len(result.errors),
    skipped=result.skipped,successful=result.wasSuccessful(),external_models=False,gpu=False)
(a.output/'summary.json').write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf8')
print(json.dumps({k:record[k] for k in ('unique_tests','tests_run','failures','errors','skipped','successful')},ensure_ascii=True));sys.exit(0 if result.wasSuccessful() else 1)

