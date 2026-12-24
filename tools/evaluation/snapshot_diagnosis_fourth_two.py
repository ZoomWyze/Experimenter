"""Create a private verification copy without disabling evaluator source freezing."""
import argparse,hashlib,json,shutil,sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
TASKS=('calorimeter_fault_diagnosis','opamp_distortion_diagnosis')
BATCH=ROOT/'runs/experiment-audit-20261124-diagnosis-fourth-two'
def main():
    p=argparse.ArgumentParser();p.add_argument('name');args=p.parse_args()
    dest=ROOT/'.runtime'/args.name
    dest.mkdir(exist_ok=False)
    ignore=shutil.ignore_patterns('__pycache__','*.pyc','node_modules')
    for name in ('src','tests','tools','scripts','deploy','docs'):
        shutil.copytree(ROOT/name,dest/name,ignore=ignore)
    for f in ROOT.iterdir():
        if f.is_file():shutil.copy2(f,dest/f.name)
    for task in TASKS:
        shutil.copytree(ROOT/'assets'/task,dest/'assets'/task,ignore=ignore)
    # The pH scene references the titration bench assets transitively.
    # No transitive titration directory is required for this pair.
    # Other tasks are not edited or tested against these external asset paths.
    # Task-path repository checks are run independently against the live checkout.
    for f in (ROOT/'assets').iterdir():
        if f.is_file():shutil.copy2(f,dest/'assets'/f.name)
    manifest={f.relative_to(dest).as_posix():hashlib.sha256(f.read_bytes()).hexdigest()
              for f in sorted(dest.rglob('*')) if f.is_file()}
    BATCH.mkdir(parents=True,exist_ok=True)
    (BATCH/(args.name+'-manifest.json')).write_text(json.dumps(dict(root=str(dest),files=manifest),indent=2),encoding='utf8')
    # The embedded runtime has a fixed ._pth; prepend this copy explicitly.
    (dest/'verify.py').write_text("import os,runpy,sys\nfrom pathlib import Path\nr=Path(__file__).parent\nos.chdir(r)\nsys.path[:0]=[str(r/'src'),str(r)]\nos.environ['DIAGNOSIS_AUDIT_OUTPUT']="+repr(str(BATCH))+"\np=sys.argv.pop(1)\nsys.argv[0]=p\nrunpy.run_path(p,run_name='__main__')\n",encoding='utf8')
    print(dest)
if __name__=='__main__':main()
