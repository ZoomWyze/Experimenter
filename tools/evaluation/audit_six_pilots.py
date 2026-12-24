"""Reproducible local audit layers; explicit new output path, no paid/GPU work."""
from __future__ import annotations
import argparse
import hashlib
import importlib
import json
import os
import subprocess
import sys
import unittest
import zipfile
from pathlib import Path

from six_audit_artifacts import TASKS, read, write, environment, digest

ROOT=Path(__file__).resolve().parents[2]


def regression(out):
    os.environ['PHYBENCH_CONFORMANCE_TASKS']=','.join(TASKS)
    groups={
        'core': ['test_'+t for t in TASKS if t!='refraction']+['test_refraction_evaluator',
            'test_six_audit_contract','test_six_prospective_protocol','test_outcome_protocol',
            'test_five_evidence_protocol','test_evidence_delivery','test_six_task_lifecycle',
            'test_audit_delivery_repairs'],
        'shared':['test_task_conformance','test_level_blind','test_public_rule_fixes',
            'test_fairness_contract','test_benchmark_opening',
            'test_evaluator_source_stamps']}
    results={}
    for name,modules in groups.items():
        with (out/(name+'-tests.log')).open('w',encoding='utf-8') as log:
            suite=unittest.TestSuite(unittest.defaultTestLoader.loadTestsFromNames(['tests.unit.'+m for m in modules]))
            r=unittest.TextTestRunner(stream=log,verbosity=2).run(suite)
        results[name]=dict(tests_run=r.testsRun,failures=len(r.failures),errors=len(r.errors),
                           skipped=len(r.skipped),passed=r.wasSuccessful(),modules=modules)
        print(name,results[name],flush=True)
    write(out/'tests.json',results)
    return all(r['passed'] for r in results.values())


def inventory(out):
    names=subprocess.check_output(['git','ls-files','--cached','--others','--exclude-standard','-z'],cwd=ROOT).decode('utf-8').split('\0')
    paths=sorted({p for p in names if p and (ROOT/p).is_file() and
        (p.startswith(('src/','tests/','tools/','assets/','docs/')) or p in ('README.md','.gitignore','pyproject.toml','AGENTS.md'))})
    write(out/'output-inventory.json',dict(sha256={p:digest(ROOT/p) for p in paths},includes_untracked=True))
    # Retain final Python/JSON source as well as exact tools used to create/check evidence.
    with zipfile.ZipFile(out/'validated-source.zip','w',zipfile.ZIP_DEFLATED) as z:
        for p in paths:
            if p.startswith(('src/','tools/','tests/')): z.write(ROOT/p,p)
    write(out/'environment.json',environment())
    return True


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('mode',choices=('static','assets','pair','variants','alternatives','feedback','probes','regression','inventory','check'))
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--seeds',type=int,default=20)
    a=p.parse_args(); out=a.output.resolve(); out.mkdir(parents=True,exist_ok=True)
    if a.mode=='static':
        from six_pilot_audit.doc_checks import run
        return run(ROOT,out)
    if a.mode=='regression': return regression(out)
    if a.mode=='inventory': return inventory(out)
    if a.mode=='check':
        from six_pilot_audit.delivery import check
        return check(ROOT,out,a.seeds)
    if a.mode=='probes':
        from six_pilot_audit.probes import run
        return run(out)
    from six_pilot_audit import layers
    layers.OUT=out
    if a.mode=='feedback': return layers.alternatives('spectral_mixture_prep')
    return getattr(layers,a.mode)()


if __name__=='__main__': raise SystemExit(0 if main() else 1)
