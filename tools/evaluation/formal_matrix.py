"""Plan and independently audit complete paired matrices; never call a model.

Formal plans require explicit models/settings and release identity. Development
fixtures are explicitly labelled and cannot be resumed as formal results.
"""
from __future__ import annotations
import argparse
import hashlib
import itertools
import json
import math
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/'src'),str(ROOT)]
from phybench.tasks import BUILTIN_TASKS
from phybench.core.durable import atomic_bytes
from tools.evaluation.formal_tasks import FORMAL_TASKS_PATH
from tools.evaluation.formal_tasks import formal_task_ids
from tools.evaluation.run_scope import validate_output_budget, validate_run_scope

SCHEMA='phybench.paired-matrix.v2'
LEGACY_SCHEMA='phybench.paired-matrix.v1'
RETRYABLE={'transient_transport','service_crash','image_transport'}
def digest(value):return hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode()).hexdigest()
def file_digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def save(path,value):atomic_bytes(Path(path),(json.dumps(value,ensure_ascii=False,allow_nan=False,indent=2)+'\n').encode())
def finite_float(value):
    number=float(value)
    if not math.isfinite(number):raise ValueError('nonfinite JSON')
    return number

def read(path):return json.loads(Path(path).read_text(encoding='utf8'),parse_float=finite_float,parse_constant=lambda x:(_ for _ in ()).throw(ValueError('nonfinite JSON')))
def strict_int(x,low,name):
    if type(x) is not int or x<low:raise ValueError(name+' must be an integer >= '+str(low))
def sha(x):return isinstance(x,str) and len(x)==64 and all(c in '0123456789abcdef' for c in x)

def build_plan(models,seeds,repetitions,release,*,task_ids=None,development=False,max_attempts=3,
               _schema=SCHEMA,_frozen_tasks=None):
    historical = _frozen_tasks is not None
    strict_int(repetitions,1,'repetitions');strict_int(max_attempts,1,'max_attempts')
    if not isinstance(seeds,list) or not seeds or len(seeds)!=len(set(seeds)):raise ValueError('unique explicit seeds required')
    for s in seeds:
        validate_run_scope(s, development=development)
    if not isinstance(models,dict) or not models:raise ValueError('explicit model settings required')
    for name,settings in models.items():
        if not isinstance(name,str) or not name.strip() or not isinstance(settings,dict) or not settings:
            raise ValueError('model name and frozen settings required')
        if not development:
            required={'provider','model','reasoning_effort','max_output_tokens','request_contracts'}
            if not required<=settings.keys() or not settings['provider'] or not settings['model']:
                raise ValueError('formal model settings incomplete')
            strict_int(settings['max_output_tokens'],1,'max_output_tokens')
            validate_output_budget(settings['max_output_tokens'],
                visual_reader=settings.get('visual_reader_max_output_tokens', 8192), historical=historical)
            if _schema==SCHEMA:
                if not historical and (
                    settings['max_output_tokens'] != 8192
                    or settings.get('visual_reader_max_output_tokens', 8192) != 8192
                ):
                    raise ValueError('current formal request and visual-reader budgets must be exactly 8192')
                frozen={'api_seed','model_revision'}
                if not frozen<=settings.keys():raise ValueError('formal sampling and model revision settings incomplete')
                sampling_keys={'temperature','top_p'} & settings.keys()
                if sampling_keys not in (set(), {'temperature','top_p'}):
                    raise ValueError('temperature and top_p must be omitted together or frozen together')
                if sampling_keys and (settings['temperature']!=0 or settings['top_p']!=1):
                    raise ValueError('when supplied, formal sampling is locked to temperature=0 and top_p=1')
                if settings['api_seed'] is not None and (type(settings['api_seed']) is not int or settings['api_seed']<0):
                    raise ValueError('api_seed must be explicitly null or a non-negative integer')
                if not isinstance(settings['model_revision'],str) or not settings['model_revision'].strip():
                    raise ValueError('formal model_revision must be an exact non-empty provider revision')
    if not sha(release):raise ValueError('verified release manifest digest required')
    if (not isinstance(task_ids,list) or not task_ids
            or any(not isinstance(task, str) or not task for task in task_ids)
            or len(set(task_ids)) != len(task_ids)):
        raise ValueError('explicit unique task ids required')
    if historical:
        tasks = _frozen_tasks
    else:
        available = {task.id: task.metadata for task in BUILTIN_TASKS.values()}
        if any(task not in available for task in task_ids):
            raise ValueError('unknown task id')
        validate_run_scope(seeds[0], development=development, task_ids=task_ids)
        tasks = {task: dict(version=available[task]['version'], levels=list(available[task]['difficulties']),
                            protocol=available[task]['evaluation_protocol']) for task in sorted(task_ids)}
    for task, identity in tasks.items():
        if (not isinstance(identity, dict) or set(identity) != {'version', 'levels', 'protocol'}
                or identity['levels'] != ['L1', 'L2', 'L3', 'L4']
                or any(not isinstance(identity[field], str) or not identity[field].strip()
                       for field in ('version', 'protocol'))):
            raise ValueError(f'invalid task identity: {task}')
    if not development:
        for settings in models.values():
            contracts=settings['request_contracts']
            if not isinstance(contracts,dict) or set(contracts)!=set(tasks):
                raise ValueError('request contracts required for every selected task')
            for task, pair in contracts.items():
                if not isinstance(pair,dict) or set(pair)!={'cli','visual'}:
                    raise ValueError('both actual per-task request contract digests required')
                # A numeric request may bind a different frozen evaluator at each level.
                for value in pair.values():
                    if sha(value):
                        continue
                    if (_schema != SCHEMA or not isinstance(value, dict)
                            or set(value) != set(tasks[task]['levels'])
                            or not all(sha(x) for x in value.values())):
                        raise ValueError('request contract digest required for every level')
    plan=dict(schema=_schema,purpose='development-fixture' if development else 'formal',tasks=tasks,
        tracks=['cli','visual'],seeds=seeds,repetitions=repetitions,models=models,release_manifest_sha256=release,
        retry_policy=dict(max_attempts=max_attempts,retryable_classes=sorted(RETRYABLE),
                          uncertain_transport='resume same session/request; do not start another attempt',
                          scientific_failure='retain; never retry'),
        statistics=dict(primary='complete_success / planned_cells; unresolved infra is not silently excluded',
            secondary='scientific_correct / scientifically_assessed; also report assessed coverage',
            weights='equal task and level; per-model per-track strata',confidence=.95,
            pairing='same task,level,seed,repetition,model; never pair across versions',
            intervals='Wilson for binary independent seeds when repetitions=1; otherwise cluster bootstrap over seeds',
            paired_difference='visual minus cli; seed-cluster bootstrap, 2000 resamples, RNG 20261125; complete pairs only with coverage',
            exclusions='none; retain every attempt and infra failure',multiple_comparisons='descriptive only; no unregistered significance claims'))
    cells=[]
    for model,task,level,seed,rep,track in itertools.product(sorted(models),sorted(tasks),('L1','L2','L3','L4'),seeds,range(repetitions),('cli','visual')):
        cell=dict(model=model,task=task,version=tasks[task]['version'],level=level,seed=seed,repetition=rep,track=track)
        cells.append(dict(cell,cell_id=digest(cell)))
    plan['cells']=cells;plan['plan_sha256']=digest(plan)
    return plan

def validate_plan(plan,expected_task_ids=None):
    if plan.get('schema') not in (SCHEMA,LEGACY_SCHEMA) or plan.get('plan_sha256')!=digest({k:v for k,v in plan.items() if k!='plan_sha256'}):
        raise ValueError('plan identity mismatch')
    if not isinstance(plan.get('tasks'), dict) or not plan['tasks']:
        raise ValueError('plan must contain frozen task identities')
    if expected_task_ids is not None and (len(expected_task_ids)!=len(set(expected_task_ids)) or set(expected_task_ids)!=set(plan['tasks'])):
        raise ValueError('plan does not match expected task selection')
    expected=build_plan(plan['models'],plan['seeds'],plan['repetitions'],plan['release_manifest_sha256'],task_ids=list(plan['tasks']),
        development=plan['purpose']=='development-fixture',max_attempts=plan['retry_policy']['max_attempts'],
        _schema=plan['schema'],_frozen_tasks=plan['tasks'])
    if plan!=expected:raise ValueError('plan cells or settings are inconsistent with the frozen plan')
    return plan

def wilson(success,n):
    if not n:return None
    z=1.959963984540054;p=success/n;d=1+z*z/n
    center=(p+z*z/(2*n))/d;half=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/d
    return [max(0.,center-half),min(1.,center+half)]

def seed_interval(values):
    import numpy as np
    if len(values)<2:return None
    a=np.asarray(values,dtype=float);rng=np.random.default_rng(20261125)
    samples=a[rng.integers(0,len(a),(2000,len(a)))].mean(axis=1)
    return [float(x) for x in np.quantile(samples,[.025,.975])]

def audit(plan,records,artifact_root,*,expected_task_ids=None):
    validate_plan(plan,expected_task_ids);root=Path(artifact_root).resolve();cells={c['cell_id']:c for c in plan['cells']};groups={}
    for record in records:
        cid=record['cell_id']
        if cid not in cells or record.get('plan_sha256')!=plan['plan_sha256']:raise ValueError('foreign cell/plan')
        if record.get('release_manifest_sha256')!=plan['release_manifest_sha256']:raise ValueError('mixed release')
        index=record['attempt'];strict_int(index,1,'attempt')
        if index>plan['retry_policy']['max_attempts']:raise ValueError('retry budget exceeded')
        group=groups.setdefault(cid,{})
        if index in group:raise ValueError('duplicate cell attempt')
        group[index]=record
        artifacts=record.get('artifacts',{})
        required={'result','full_result','transcript'}
        if cells[cid]['track']=='visual':required|={'trajectory','model_inputs'}
        if not required<=artifacts.keys():raise ValueError('missing artifact roles')
        for entry in artifacts.values():
            path=(root/entry['path']).resolve()
            if not path.is_relative_to(root) or not path.is_file() or file_digest(path)!=entry['sha256']:
                raise ValueError('artifact missing, changed, or escaped run root')
        actual=read(root/artifacts['result']['path'])
        if actual!=record['result']:raise ValueError('summary differs from durable result')
        full=read(root/artifacts['full_result']['path'])
        if full.get('result')!=actual:raise ValueError('full_result/result mismatch')
        cell=cells[cid]
        for key,expected in [('task',cell['task']),('seed',cell['seed']),('difficulty',cell['level']),('version',cell['version'])]:
            if actual.get(key)!=expected:raise ValueError('result '+key+' differs from cell')
        if plan['purpose']=='formal':
            binding=actual.get('numeric_benchmark_identity' if cell['track']=='cli' else 'benchmark_identity',{})
            runtime=binding.get('runtime',{})
            settings={k:v for k,v in plan['models'][cell['model']].items() if k!='request_contracts'}
            contract=(runtime.get('contract_sha256') if cell['track']=='cli' else
                      binding.get('task_identity',{}).get('request_contract_sha256'))
            expected_contract=plan['models'][cell['model']]['request_contracts'][cell['task']][cell['track']]
            if isinstance(expected_contract, dict):
                expected_contract=expected_contract[cell['level']]
            if (runtime.get('release_manifest_sha256')!=plan['release_manifest_sha256'] or
                binding.get('model_settings')!=settings or contract!=expected_contract):
                raise ValueError('result runtime/model/request binding mismatch')
            if plan['schema']==SCHEMA:
                observed=actual.get('observed_model_revisions') or []
                if (actual.get('model_revision')!=settings['model_revision'] or not observed
                        or any(x!=settings['model_revision'] for x in observed)):
                    raise ValueError('response model revision differs from frozen formal revision')
        outcome=actual.get('outcome',{});status=actual.get('status')
        if status not in ('passed','failed','invalid','infra_error'):raise ValueError('unclassified result status')
        for key in ('scientific_result_correct','budget_compliant','complete_task_success'):
            if type(outcome.get(key)) is not bool and outcome.get(key) is not None:raise ValueError('nonboolean outcome')
        if status!='infra_error':
            if any(type(outcome.get(k)) is not bool for k in ('scientific_result_correct','budget_compliant','complete_task_success')) or type(actual.get('valid')) is not bool:
                raise ValueError('missing evaluated outcome fields')
            if (status=='invalid') == actual['valid']:raise ValueError('status/valid mismatch')
            expected=actual['valid'] and outcome['budget_compliant'] and outcome['scientific_result_correct']
            if outcome['complete_task_success']!=expected or actual.get('passed') is not expected or (status=='passed')!=expected:
                raise ValueError('contradictory outcome')
        elif actual.get('passed') is True or outcome.get('complete_task_success') is True:raise ValueError('infra cannot pass')
    selected={};attempt_infra=0
    for cid,group in groups.items():
        if sorted(group)!=list(range(1,len(group)+1)):raise ValueError('attempt history has gaps')
        rows=[group[k] for k in sorted(group)]
        for row in rows[:-1]:
            r=row['result']
            if r['status']!='infra_error' or r.get('failure_class') not in RETRYABLE:raise ValueError('illegal retry after scientific/unknown failure')
        selected[cid]=rows[-1]['result'];attempt_infra+=sum(r['result']['status']=='infra_error' for r in rows)
    strata=[]
    for model,task,level,track in itertools.product(sorted(plan['models']),sorted(plan['tasks']),('L1','L2','L3','L4'),('cli','visual')):
        wanted=[c for c in cells.values() if (c['model'],c['task'],c['level'],c['track'])==(model,task,level,track)]
        results=[selected[c['cell_id']] for c in wanted if c['cell_id'] in selected]
        success=sum(r.get('outcome',{}).get('complete_task_success') is True for r in results)
        assessed=[r for r in results if type(r.get('outcome',{}).get('scientific_result_correct')) is bool]
        correct=sum(r['outcome']['scientific_result_correct'] for r in assessed)
        byseed=[sum(selected.get(c['cell_id'],{}).get('outcome',{}).get('complete_task_success') is True for c in wanted if c['seed']==s)/plan['repetitions'] for s in plan['seeds']]
        strata.append(dict(model=model,task=task,level=level,track=track,planned=len(wanted),recorded=len(results),
            complete_success=success,complete_rate=success/len(wanted),
            complete_rate_ci95=wilson(success,len(wanted)) if plan['repetitions']==1 else seed_interval(byseed),
            scientific_correct=correct,scientific_assessed=len(assessed),scientific_rate=correct/len(assessed) if assessed else None,
            infra=sum(r['status']=='infra_error' for r in results),missing=len(wanted)-len(results)))
    paired=[]
    for model,task,level in itertools.product(sorted(plan['models']),sorted(plan['tasks']),('L1','L2','L3','L4')):
        differences=[];n=0
        for seed in plan['seeds']:
            ds=[]
            for rep in range(plan['repetitions']):
                pair=[c for c in cells.values() if (c['model'],c['task'],c['level'],c['seed'],c['repetition'])==(model,task,level,seed,rep)]
                values={c['track']:selected.get(c['cell_id']) for c in pair}
                if all(values.get(t) is not None and values[t]['status']!='infra_error' for t in ('cli','visual')):
                    ds.append(int(values['visual']['outcome']['complete_task_success'])-int(values['cli']['outcome']['complete_task_success']));n+=1
            if len(ds)==plan['repetitions']:differences.append(sum(ds)/len(ds))
        paired.append(dict(model=model,task=task,level=level,observed_pairs=n,complete_seed_clusters=len(differences),
            paired_difference=sum(differences)/len(differences) if differences else None,ci95=seed_interval(differences)))
    terminal=sum(r['status']!='infra_error' for r in selected.values())
    return dict(plan_sha256=plan['plan_sha256'],purpose=plan['purpose'],planned=len(cells),recorded=len(selected),
        attempts=len(records),attempt_infra=attempt_infra,missing=len(cells)-len(selected),terminal=terminal,
        matrix_complete=terminal==len(cells),strata=strata,paired=paired,
        macro_complete_rate={model:{track:sum(s['complete_rate'] for s in strata if s['model']==model and s['track']==track)/(4*len(plan['tasks'])) for track in ('cli','visual')} for model in plan['models']},
        statistical_scope='descriptive intervals; paired CI uses complete seed clusters, missingness disclosed; no significance claims')

def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='command',required=True)
    create=sub.add_parser('plan');create.add_argument('--models',type=Path,required=True);create.add_argument('--seeds',type=int,nargs='+',required=True)
    create.add_argument('--repetitions',type=int,required=True);create.add_argument('--release-manifest',type=Path,required=True)
    create.add_argument('--release-source',type=Path,required=True)
    selection=create.add_mutually_exclusive_group(required=False)
    selection.add_argument('--tasks',nargs='+',help='Explicit registered task IDs for this plan')
    selection.add_argument('--task-file',type=Path,default=FORMAL_TASKS_PATH,
                           help='JSON file containing the formal task selection (default: current 50)')
    create.add_argument('--development',action='store_true');create.add_argument('--output',type=Path,required=True)
    check=sub.add_parser('audit');check.add_argument('--plan',type=Path,required=True);check.add_argument('--records',type=Path,required=True)
    check.add_argument('--artifact-root',type=Path,required=True);check.add_argument('--output',type=Path,required=True)
    check.add_argument('--task-file',type=Path,
                       help='Independently require this task selection (default: use the frozen plan selection)')
    a=p.parse_args()
    if a.output.exists():raise FileExistsError('preserve previous evidence; use a new output')
    if a.command=='plan':
        from tools.repository.prepare_release import manifest_at,verify
        if ROOT.resolve()!=a.release_source.resolve():
            raise ValueError('run the planner from the verified release snapshot')
        verify(a.release_source,manifest_at(a.release_manifest))
        task_ids=a.tasks if a.tasks is not None else read(a.task_file)['tasks']
        value=build_plan(read(a.models),a.seeds,a.repetitions,file_digest(a.release_manifest),task_ids=task_ids,development=a.development)
    else:
        expected = read(a.task_file)['tasks'] if a.task_file else None
        value = audit(read(a.plan),read(a.records),a.artifact_root,expected_task_ids=expected)
    save(a.output,value);print(a.output)

if __name__=='__main__':main()
