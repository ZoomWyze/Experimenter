"""Recover only byte-exact matches of old input hashes from retained source zips."""
import hashlib
import json
import zipfile
import subprocess
from pathlib import Path
from six_audit_artifacts import read, write


def run(root, out):
    old=root/'runs/experiment-audit-20261118-six-pilots'
    inventory=read(old/'input-inventory.json')
    dirty={line[3:].replace('\\','/') for line in inventory['git_status'].splitlines() if line[:2]!='??'}
    targets={r['path']:r['before'] for r in read(old/'changes-from-input.json')['changed']
             if r['path'] in dirty and r['path'].startswith('src/') and r['path'].endswith('.py')}
    found={}; checked=[]; errors=[]
    paths=sorted((root/'runs').rglob('evaluator-source.zip'),key=lambda p:('20261118' not in str(p),str(p)))
    for path in paths:
        if len(found)==len(targets): break
        checked.append(path.relative_to(root).as_posix())
        try:
            with zipfile.ZipFile('\\\\?\\'+str(path.resolve())) as z:
                for target,expected in targets.items():
                    if target in found: continue
                    short=target.removeprefix('src/')
                    names=[n for n in z.namelist() if n.replace('\\','/').endswith(short)]
                    for name in names:
                        raw=z.read(name)
                        if hashlib.sha256(raw).hexdigest()!=expected: continue
                        dest=out/'recovered-original-source'/target
                        dest.parent.mkdir(parents=True,exist_ok=True); dest.write_bytes(raw)
                        found[target]=dict(sha256=expected,archive=path.relative_to(root).as_posix(),member=name)
        except Exception as exc:
            errors.append(dict(archive=str(path),error=repr(exc)))
    listing=subprocess.check_output(['rg','--files','--hidden','--no-ignore','runs','.runtime'],cwd=root).decode('utf-8').splitlines()
    candidates=[n.replace('\\','/') for n in listing if n.endswith('.py') and str(out.relative_to(root)).replace('\\','/') not in n.replace('\\','/')]
    loose=[]
    for target,expected in targets.items():
        if target in found: continue
        for name in candidates:
            if not name.endswith('/'+target.removeprefix('src/')): continue
            loose.append(name)
            try: raw=(root/name).read_bytes()
            except OSError: continue
            if hashlib.sha256(raw).hexdigest()!=expected: continue
            dest=out/'recovered-original-source'/target; dest.parent.mkdir(parents=True,exist_ok=True); dest.write_bytes(raw)
            found[target]=dict(sha256=expected,file=name)
            break
    data=dict(targets=targets,recovered=found,unrecovered={p:h for p,h in targets.items() if p not in found},
              archives_checked=checked,errors=errors,
              loose_files_checked=loose,
              note='Only matching SHA-256 bytes count as recovery; no reconstruction is labelled original source.')
    write(out/'baseline-recovery.json',data)
    print('original dirty source',len(targets),'recovered',len(found),'archives',len(checked),flush=True)
    return data


if __name__=='__main__':
    root=Path(__file__).resolve().parents[3]
    run(root,root/'runs/experiment-audit-20261119-six-pilots-remediation')
