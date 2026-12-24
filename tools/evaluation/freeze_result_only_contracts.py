"""Freeze/check current result-only task contracts; no rendering or model calls.

This is a developer inventory, not proof of release or visual comparability.
Preserve any old contract in the audit batch before regenerating it.
"""
from __future__ import annotations
import argparse
import ast
import hashlib
import importlib
import json
import os
from pathlib import Path
from tools.evaluation.formal_tasks import formal_task_ids

ROOT = Path(__file__).resolve().parents[2]


def build_contract(task_id, root=ROOT):
    from phybench.tasks import get_task
    from phybench.studio.catalog import get_task_config, system_instructions_for
    from phybench.robot_free.isolation import dispatch, public_tools
    from phybench.robot_free.plugins import get_robot_free_plugin
    import tempfile
    task = get_task(task_id)
    if task.metadata.get('evaluation_protocol') != 'scientific-result-only-v1':
        raise ValueError(f'{task_id}: only result-only tasks can be frozen by this command')
    if task.metadata.get('public_precision_policy') != 'hidden-evaluation-precision-v1':
        raise ValueError(f'{task_id}: public precision policy is missing or incompatible')
    studio = get_task_config(task_id)
    if tuple(row['id'] for row in studio.difficulties) != tuple(task.metadata['difficulties']):
        raise ValueError(f'{task_id}: Studio difficulty metadata differs from spec.py')
    folder = root/task.package_dir
    try:
        contract = importlib.import_module('phybench.tasks.'+task_id+'.contract')
    except ImportError as exc:
        raise ValueError(f'{task_id}: contract.py is required for a frozen result-only task') from exc
    evaluator = importlib.import_module('phybench.tasks.'+task_id+'.evaluator')
    array_contract = task.metadata.get('array_arithmetic_protocol') == 'bounded-array-program-v1'
    instrument_help = contract.HELP if array_contract else contract.INSTRUMENT_HELP
    submit_contract = (next(tool['parameters'] for tool in studio.tools if tool['name'] == 'submit')
                       if array_contract else contract.SUBMIT_CONTRACT)
    # Preserve literal IDs and dynamic expressions separately. An AST inventory
    # cannot honestly call a dynamic prefix an exhaustive runtime ID list.
    tree = ast.parse((folder/'evaluator.py').read_text(encoding='utf8'))
    check_calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call)
                   and ((isinstance(node.func, ast.Name) and node.func.id == 'check')
                        or (isinstance(node.func, ast.Attribute) and node.func.attr == 'check'))
                   and node.args]
    check_ids = sorted({node.args[0].value for node in check_calls
                        if isinstance(node.args[0], ast.Constant)
                        and isinstance(node.args[0].value, str)})
    check_expressions = sorted({ast.unparse(node.args[0]) for node in check_calls})
    if not check_expressions:
        raise ValueError(f'{task_id}: evaluator has no task-specific scientific check')
    from phybench.core.discovery_contract import enabled as discovery_enabled
    from phybench.core.discovery_result import response_plugin
    discovery=discovery_enabled(task_id)
    limits = response_plugin(task_id).response_limits if discovery else None
    native_inventory={'literal_ids':check_ids,'expressions':check_expressions}
    if discovery:
        check_ids=['quantitative_relationship_'+key for key in limits]
        check_ids.extend(getattr(evaluator, 'FREEZE_EXTRA_CHECK_IDS', ()))
        check_expressions=[repr(key) for key in check_ids]
    files = [p for p in folder.rglob('*') if p.is_file() and p.suffix in ('.py','.json')]
    files.extend(p for p in (root/'src/phybench/tasks').glob('*')
                 if p.is_file() and p.suffix in ('.py','.json'))
    for namespace in ('core','robot_free','studio','labkit','agent'):
        files.extend(p for p in (root/'src/phybench'/namespace).rglob('*')
                     if p.is_file() and p.suffix in ('.py','.json'))
    manifest = {p.relative_to(root).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(set(files))}
    with tempfile.TemporaryDirectory() as directory:
        lab = get_robot_free_plugin(task_id).create_lab(seed=0, difficulty='L1', output_dir=directory)
        from phybench.core.public_precision import require_private_precision
        require_private_precision(lab.help(),task_id+'.source_help')
        public_help = dispatch(public_tools(lab), {'name': 'help', 'args': [], 'kwargs': {}})
        from tools.evaluation.run_numerical_model import numeric_task
        numeric = numeric_task(task_id, lab)
        visual_lab = get_robot_free_plugin(task_id).create_visual_lab(seed=0, difficulty='L1', output_dir=directory)
        require_private_precision(visual_lab.help(),task_id+'.visual_source_help')
        visual_help = dispatch(public_tools(visual_lab), {'name': 'help', 'args': [], 'kwargs': {}})
    from phybench.core.public_precision import require_private_precision
    require_private_precision({'prompt': studio.task_prompt, 'tools': studio.tools,
                              'help': visual_help, 'numeric_prompt': numeric.task_prompt,
                              'numeric_tools': numeric.tools, 'numeric_help': public_help}, task_id)
    return {'schema_version':6,'task':task_id,'task_version':task.metadata['version'],
        'public_precision_policy':task.metadata['public_precision_policy'],
        'scientific_answer_protocol':task.metadata.get('scientific_answer_protocol','native-task-results'),
        'evaluation_protocol':task.metadata['evaluation_protocol'],
        'condition_protocol':task.metadata.get('condition_protocol', 'law-observation-2x2-v1'),
        'implemented_levels':list(task.metadata['difficulties']),
        'tracks':[track.id for track in task.tracks],
        'status':'current-source-contract-local-review-candidate',
        'eligible_for_pure_modality_comparison':False,
        'final_result_acceptance':{'source':f'{task.package_dir}/evaluator.py',
            'evaluator_version':evaluator.EVALUATOR_VERSION,
            'literal_scientific_check_ids':check_ids,
            'scientific_check_id_expressions':check_expressions,
            'check_inventory_method':'expanded response output gates' if discovery else 'AST literals and expressions; dynamic expressions are not expanded runtime IDs',
            'execution_checks':['valid_submission','request_budget'],
            'success_formula':'valid_submission AND budget_compliant AND scientific_result_correct',
            'request_budget':200,'evidence_assessment':'not_assessed',
            'diagnostics_affect_success':False,
            'observation_review_is_scientific_result': True,
            'observation_review_scope': 'L1/L2/L3/L4: required, format-validated and scientifically assessed',
            'observation_review_verification': 'publicly required reliability judgment and localization; hidden truth checked privately; no minimum acquisition count'},
        'public_contract':{'prompt':studio.task_prompt, 'instrument_help_receipt':visual_help,
                          'system_instructions':system_instructions_for(studio),
                          'studio_tools':list(studio.tools),
                          'numeric':{'prompt':numeric.task_prompt,'tools':list(numeric.tools),
                                     'instrument_help_receipt':public_help}},
        'developer_private_task_contract':{'prompt':contract.PROMPT,
                          'instrument_help':instrument_help,
                          'submit_contract':submit_contract,
                          'warning':'Raw task constants are not the actual model-visible public projection.'},
        'developer_native_compatibility':native_inventory if discovery else None,
        'precision':{'visual_blind_read_uncertainty':None,'blind_read_status':'not_performed',
                     'display_resolution_is_visual_uncertainty':False,
                     'response_output_limits':json.loads(json.dumps(limits)) if discovery else None,
                     'response_comparison':'max over independent domain queries and each output coordinate of abs(predicted-true)/max(absolute_floor,relative_floor*abs(true)); <=1+1e-10' if discovery else None,
                     'local_input_propagation':getattr(evaluator, 'FREEZE_LOCAL_INPUT_PROPAGATION', None)},
        'source_manifest':manifest,
        'source_manifest_sha256':hashlib.sha256(json.dumps(manifest,sort_keys=True).encode()).hexdigest(),
        'unverified':{'rtx':True,'real_agent':True,'release':True}}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tasks',nargs='+',default=list(formal_task_ids()))
    parser.add_argument('--output',type=Path,default=ROOT/'docs/scientific-contracts')
    parser.add_argument('--check',action='store_true')
    args=parser.parse_args()
    outside_scope=set(args.tasks)-set(formal_task_ids())
    if outside_scope:
        raise ValueError(f"Tasks are outside the current formal 50: {sorted(outside_scope)}")
    # This developer command explicitly selects its scope. Avoid importing
    # unrelated, possibly in-progress Studio plugins when no scope was set.
    os.environ.setdefault('PHYBENCH_ENABLED_TASKS', ','.join(args.tasks))
    if not args.check:args.output.mkdir(parents=True,exist_ok=True)
    differences=[]
    for task_id in args.tasks:
        expected=build_contract(task_id)
        path=args.output/(task_id+'.json')
        if args.check:
            try:
                actual=json.loads(path.read_text(encoding='utf8'))
            except (OSError, json.JSONDecodeError) as exc:
                differences.append(f'{task_id}: cannot read contract ({exc})')
                continue
            if actual != expected:
                changed=sorted(key for key in set(expected)|set(actual) if expected.get(key)!=actual.get(key))
                differences.append(f'{task_id}: stale contract fields {changed}')
                continue
        else:path.write_text(json.dumps(expected,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
        print(f'{task_id}: current contract '+('verified' if args.check else 'frozen'))
    if differences:
        raise SystemExit('Contract freeze differences found:\n'+'\n'.join(differences))
    return 0


if __name__=='__main__':raise SystemExit(main())
