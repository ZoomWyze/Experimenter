"""Isolated source snapshot and blind baselines for the diagnosis review.

Never changes historical runs, starts a model, or uses a GPU.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[2]


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf8')


def snapshot(out, name):
    dest = ROOT / '.runtime' / name
    dest.mkdir(exist_ok=False)
    ignore = shutil.ignore_patterns('__pycache__', '*.pyc', 'node_modules')
    for folder in ('src', 'tests', 'tools', 'scripts', 'deploy', 'docs', 'assets'):
        shutil.copytree(ROOT / folder, dest / folder, ignore=ignore)
    for source in ROOT.iterdir():
        if source.is_file():
            shutil.copy2(source, dest / source.name)
    manifest = {p.relative_to(dest).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in sorted(dest.rglob('*')) if p.is_file()}
    write(out / (name + '-manifest.json'), dict(root=str(dest), files=manifest))
    (dest / 'verify.py').write_text(
        'import os,runpy,sys\nfrom pathlib import Path\n'
        'r=Path(__file__).parent\nos.chdir(r)\nsys.path[:0]=[str(r/"src"),str(r)]\n'
        'p=sys.argv.pop(1)\nsys.argv[0]=p\nrunpy.run_path(p,run_name="__main__")\n', encoding='utf8')
    print(dest, flush=True)


def guessing(out):
    rows = []
    for group in ('first_two', 'next_two', 'third_two', 'fourth_two', 'fifth_two', 'last'):
        source = ROOT / 'tools/evaluation' / ('diagnosis_' + group + '_guessing.py')
        directory = out / group
        directory.mkdir(parents=True, exist_ok=False)
        script = source.read_text(encoding='utf8')
        # The oldest script predates the output override. Relocate only its
        # destination literal in a retained copy; scientific logic is unchanged.
        old = "Path('runs/experiment-audit-20261123-diagnosis-first-two/guessing.json')"
        transforms = []
        if group == 'first_two':
            assert script.count(old) == 1
            script = script.replace(old, 'Path(' + repr(str(directory / 'guessing.json')) + ')')
            transforms.append('replace the single historical output path with this batch path')
        target = directory / source.name
        script = 'import sys\nsys.path[:0]=' + repr([str(ROOT / 'src'), str(ROOT)]) + '\n' + script
        transforms.append('prepend the fixed source copy to child sys.path; embedded Python ignores PYTHONPATH')
        target.write_text(script, encoding='utf8')
        env = dict(os.environ, DIAGNOSIS_AUDIT_OUTPUT=str(directory))
        command = [sys.executable, str(target)]
        record = dict(argv=command, cwd=str(ROOT), interpreter=sys.executable,
                      original_source=str(source), original_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                      executed_sha256=hashlib.sha256(target.read_bytes()).hexdigest(), transforms=transforms,
                      started_unix=time.time(), no_model_calls=True, no_rtx=True)
        write(directory / 'command.json', record)
        with (directory / 'stdout.log').open('w', encoding='utf8') as log:
            result = subprocess.run(command, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT)
        record.update(exit_code=result.returncode, elapsed_seconds=time.time() - record['started_unix'])
        write(directory / 'command.json', record)
        if result.returncode:
            raise RuntimeError('baseline failed: ' + group)
        rows.extend(json.loads((directory / 'guessing.json').read_text(encoding='utf8')))
        print(group, 'blind baselines complete', flush=True)
    write(out / 'guessing-matrix.json', rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase', choices=('snapshot', 'guessing'))
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--name', default='diagnosis-comprehensive-review-v1')
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    record = dict(argv=sys.argv, cwd=str(Path.cwd()), interpreter=sys.executable, started_unix=time.time())
    command_path = out / (args.phase + '-command.json')
    if command_path.exists():
        raise FileExistsError(command_path)
    write(command_path, record)
    ok = False
    try:
        snapshot(out, args.name) if args.phase == 'snapshot' else guessing(out)
        ok = True
    finally:
        record.update(exit_code=int(not ok), elapsed_seconds=time.time() - record['started_unix'])
        write(command_path, record)
    return int(not ok)


if __name__ == '__main__':
    raise SystemExit(main())
