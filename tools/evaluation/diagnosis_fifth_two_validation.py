"""Execute matrix, independent seeds and science with a shared public-data fit cache."""
import json,os,runpy,sys,time
from pathlib import Path
out=Path(os.environ['DIAGNOSIS_AUDIT_OUTPUT']);rows=[]
for argv in [
 ['tools/evaluation/audit_diagnosis_fifth_two.py'],
 ['tools/evaluation/audit_diagnosis_fifth_two.py','--seeds','71','137','503','917','--name','independent-matrix'],
 ['tools/evaluation/diagnosis_fifth_two_science.py']]:
    record=dict(argv=argv,cwd=str(Path.cwd()),interpreter=sys.executable,started_unix=time.time(),mechanism='sequential runpy in one process; fit memoization indexed only by complete displayed observations and experimental conditions')
    sys.argv=argv
    try:
        runpy.run_path(argv[0],run_name='__main__');code=0
    except SystemExit as e:code=e.code or 0
    record.update(exit_code=code,elapsed_seconds=time.time()-record['started_unix']);rows.append(record)
    (out/'validation-steps.json').write_text(json.dumps(rows,indent=2),encoding='utf8')
    if code:raise SystemExit(code)
