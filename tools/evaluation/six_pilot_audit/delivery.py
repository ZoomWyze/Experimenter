"""Verify retained evidence and replay every claimed reference, including failures."""
import json
import tempfile
import re
from pathlib import Path
from six_audit_artifacts import (TASKS, LEVELS, TRACKS, ARTIFACTS, read, write, digest,
                                row_from_episode, run_episode, summary, episode_path)


def normalized(value, folder):
    resolved=folder.resolve()
    prefixes=(str(resolved),resolved.as_posix())
    def walk(item):
        if isinstance(item,str):
            for prefix in prefixes: item=item.replace(prefix,'<EPISODE>')
            return item
        if isinstance(item,list): return [walk(v) for v in item]
        if isinstance(item,dict): return {k:walk(v) for k,v in item.items()}
        return item
    return walk(value)


def inspect_records(refs, expected):
    recorded=read(refs/'summary.json'); rows=[]; errors=[]
    actual=[(r['task'],r['level'],r['track'],r['seed']) for r in recorded['rows']]
    if actual!=expected:
        errors.append('reference coverage/order differs from the required task/level/track/seed matrix')
    for key in expected:
        try:
            rows.append(row_from_episode(refs,*key))
        except Exception as exc:
            errors.append(f'{key}: missing/unreadable episode artifact: {exc}')
    if summary(rows)!=recorded:
        errors.append('summary differs from independently recomputed episode records')
    return rows,errors


def compare_episodes(old, new):
    return [n for n in ARTIFACTS if normalized(read(old/n),old)!=normalized(read(new/n),new)]


def check(root, out, seeds):
    refs=out/'references'
    expected=[(t,l,k,s) for t in TASKS for l in LEVELS for k in TRACKS for s in range(seeds)]
    rows,errors=inspect_records(refs,expected); replay=[]
    if errors:
        write(out/'delivery-integrity.json',dict(passed=False,summary_errors=errors,replay=[]))
        print('delivery rejected',errors,flush=True)
        return False
    # Retain replay outputs too. No skip flag: acceptance entails actual reevaluation.
    replay_root=out/'delivery-replay'
    replay_root.mkdir(exist_ok=False)
    for task in TASKS:
        for key in [k for k in expected if k[0]==task]:
            try:
                fresh=run_episode(replay_root,*key)
                rel=episode_path(*key); old=refs/rel; new=replay_root/rel
                mismatches=compare_episodes(old,new)
                replay.append(dict(task=key[0],level=key[1],track=key[2],seed=key[3],
                                   mismatches=mismatches,passed=not mismatches and not fresh['infra_error']))
            except Exception as exc:
                replay.append(dict(task=key[0],level=key[1],track=key[2],seed=key[3],passed=False,error=repr(exc)))
        print('delivery replay',task, sum(r['passed'] for r in replay if r['task']==task),flush=True)
    baseline=read(root/'runs/experiment-audit-20261118-six-pilots/input-inventory.json')['sha256']
    preserved=[]
    for name,old in baseline.items():
        p=root/name
        if (name.startswith('assets/') and p.suffix.lower() in ('.usd','.usda','.usdc','.png','.jpg','.jpeg')) or (
                name.endswith('/model.py') and any('/'+t+'/' in name for t in TASKS)):
            preserved.append(dict(path=name,before=old,actual=digest(p),unchanged=digest(p)==old))
    inventory=read(out/'output-inventory.json')['sha256']
    mismatches=[p for p,sha in inventory.items() if not (root/p).is_file() or digest(root/p)!=sha]
    manifests=[]
    for task in TASKS:
        manifest=read(root/'assets'/task/'remediation-source-manifest.json')
        bad=[p for p,sha in manifest['files'].items() if not (root/p).is_file() or digest(root/p)!=sha]
        manifests.append(dict(task=task,files=len(manifest['files']),mismatches=bad))
    tests=read(out/'tests.json'); test_logs=[]
    for group,data in tests.items():
        log=(out/(group+'-tests.log')).read_text(encoding='utf-8')
        count=re.search(r'^Ran (\d+) tests? in ',log,re.M)
        okay=(bool(count) and int(count[1])==data['tests_run'] and log.rstrip().endswith('OK')
              and data['passed'] and data['failures']==0 and data['errors']==0)
        test_logs.append(dict(group=group,passed=okay,tests=data['tests_run']))
    links=__import__('six_pilot_audit.doc_checks',fromlist=['check_links']).check_links(out/'README.md')
    result=dict(summary_errors=errors,replay=replay,preserved_from_original_input=preserved,
                output_inventory_mismatches=mismatches,report_links=links,
                source_asset_manifests=manifests,
                unit_test_log_checks=test_logs,
                passed=not errors and len(replay)==len(expected) and all(r['passed'] for r in replay)
                and all(r['unchanged'] for r in preserved) and not mismatches
                and all(not r['mismatches'] for r in manifests)
                and all(r['passed'] for r in test_logs)
                and all(r['exists'] and r['anchor_valid'] for r in links))
    write(out/'delivery-integrity.json',result)
    print('delivery',result['passed'],'summary errors',errors,'replay failures',
          [r for r in replay if not r['passed']], 'inventory mismatches',mismatches,flush=True)
    return result['passed']
