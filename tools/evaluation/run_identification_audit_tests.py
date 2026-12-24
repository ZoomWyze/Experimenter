"""Run explicit unittest IDs and retain exact invocation and unique counts."""
import argparse, contextlib, json, os, sys, time, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/'src'),str(ROOT)]
os.environ.setdefault('PHYBENCH_STUDIO_ACCESS_TOKEN','test-token-'+'x'*32)

def flatten(suite):
    for item in suite:
        if isinstance(item,unittest.TestSuite):yield from flatten(item)
        else:yield item.id()

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,required=True);parser.add_argument('tests',nargs='+');args=parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    suite=unittest.defaultTestLoader.loadTestsFromNames(args.tests)
    ids=list(flatten(suite))
    command=dict(argv=sys.argv,cwd=str(Path.cwd()),interpreter=sys.executable,tests=args.tests,
                 test_ids=ids,unique_test_ids=sorted(set(ids)),environment={k:os.environ[k] for k in ('PHYBENCH_CONFORMANCE_TASKS',) if k in os.environ})
    (args.output/'command.json').write_text(json.dumps(command,indent=2)+'\n',encoding='utf8')
    start=time.monotonic()
    with (args.output/'unittest.log').open('w',encoding='utf8') as log:
        result=unittest.TextTestRunner(stream=log,verbosity=2).run(suite)
    summary=dict(exit_code=int(not result.wasSuccessful()),seconds=time.monotonic()-start,executions=result.testsRun,
                 unique_test_ids=len(set(ids)),failures=[{'id':t.id(),'traceback':e} for t,e in result.failures],
                 errors=[{'id':t.id(),'traceback':e} for t,e in result.errors],skipped=[{'id':t.id(),'reason':r} for t,r in result.skipped])
    (args.output/'exit.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf8')
    print(json.dumps({k:v for k,v in summary.items() if k not in ('failures','errors')},indent=2))
    print('failures',len(result.failures),'errors',len(result.errors))
    return summary['exit_code']

if __name__=='__main__':raise SystemExit(main())
