"""Read-only local equivalents of task-check, plugin-check and repo-check."""
import json,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
out=Path(sys.argv[1]);out.mkdir(parents=True,exist_ok=True)
commands=[('task-check',[sys.executable,'-c',"import sys,runpy;sys.path[:0]=['src','.'];sys.argv=['phybench.tasks','check','all','--root','.'];runpy.run_module('phybench.tasks',run_name='__main__')"]),
          ('plugin-check',[sys.executable,'-c',"import sys,runpy;sys.path[:0]=['src','.'];sys.argv=['check_capabilities.py'];runpy.run_path('tools/repository/check_capabilities.py',run_name='__main__')"]),
          ('repo-check',[sys.executable,'tools/repository/check_repository.py','--root','.'])]
rows=[]
for name,cmd in commands:
    row=dict(name=name,command=cmd,cwd=str(ROOT),interpreter=sys.executable)
    (out/(name+'-command.json')).write_text(json.dumps(row,indent=2)+'\n',encoding='utf8')
    start=time.monotonic()
    with (out/(name+'.log')).open('w',encoding='utf8') as f:r=subprocess.run(cmd,cwd=ROOT,stdout=f,stderr=subprocess.STDOUT)
    row.update(exit_code=r.returncode,seconds=time.monotonic()-start);rows.append(row);print(name,r.returncode,flush=True)
(out/'exit.json').write_text(json.dumps(rows,indent=2)+'\n',encoding='utf8')
raise SystemExit(int(any(r['exit_code'] for r in rows)))
