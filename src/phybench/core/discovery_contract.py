"""Task-owned, level-independent apparatus contracts for autonomous discovery.

No generator family, hidden mechanism, candidate kernel or answer parameter
coordinates are supplied. Only observable controls and measurable outputs are
specified. Historical native parameter submissions remain developer-side.
"""
from __future__ import annotations

import copy
from .response_expression import LANGUAGE_HELP
from .observation_review import PUBLIC_CONTRACT


from collections.abc import Mapping
import importlib

REMOVED_TOOLS = frozenset({'calculate_response','calculate_candidates','commit_prediction',
                           'record_prediction','commit_diagnosis','record_diagnosis'})

def enabled(task_id):
    from phybench.tasks import get_task
    try:
        return get_task(task_id).metadata.get('scientific_answer_protocol') == 'autonomous-response-model-v1'
    except KeyError:
        return False

def task_contract(task_id):
    if not enabled(task_id):
        raise KeyError(task_id)
    return importlib.import_module('phybench.tasks.' + task_id + '.contract').DISCOVERY_CONTRACT

class _Contracts(Mapping):
    def __iter__(self):
        from phybench.tasks import BUILTIN_TASKS
        return iter(task.id for task in BUILTIN_TASKS.values() if enabled(task.id))
    def __len__(self):
        return sum(1 for _ in self)
    def __getitem__(self, task_id):
        return task_contract(task_id)

CONTRACTS = _Contracts()


def variables(task_id):
    return tuple(s.strip() for s in task_contract(task_id)[2].split(','))


def prompt(task_id):
    return task_contract(task_id)[0]


def help_observation(lab, old):
    objective, manual, inputs, outputs = task_contract(lab.task_id)
    module = importlib.import_module('phybench.tasks.' + lab.task_id + '.contract')
    apparatus={key:copy.deepcopy(old[key]) for key in getattr(module, 'DISCOVERY_PUBLIC_FIELDS', ()) if key in old}
    names=list(old.get('tools',[]))
    from phybench.tasks import get_task
    arithmetic = get_task(lab.task_id).metadata.get('user_arithmetic_protocol') == 'bounded-user-arithmetic-v1'
    calculation_help = {}
    if arithmetic and 'calculate' not in names:
        names.append('calculate')
    if arithmetic:
        from phybench.robot_free.user_arithmetic import HELP
        calculation_help['calculation_help'] = HELP
    select_tools = getattr(module, 'discovery_tools', None)
    if select_tools:
        names = select_tools(lab, names)
    return dict(apparatus,goal=objective,instruments=manual,
        tools=[n for n in names if n not in REMOVED_TOOLS],
        measurement_units=copy.deepcopy(getattr(lab,'measurement_units',{})),
        numeric_readings_available=not getattr(lab,'visual_only',False),
          model_inputs=inputs,model_outputs=outputs,model_language=LANGUAGE_HELP,
        **calculation_help,
        submission='Submit response_model describing the quantitative relationships of the original specimen, with the named outputs and units. Any finite, computable, scientifically equivalent representation is accepted over the declared observable domain. Free text may explain your conclusion but cannot replace a quantitative model. No experiment order, sampling count or prediction commitment is required. At most200 tool requests including errors and submit. The first valid submission closes the experiment. '+PUBLIC_CONTRACT)


def schema(task_id=None):
    output_schema={'type':'object','additionalProperties':{'type':'string','maxLength':12000}}
    if task_id is not None:
        output_schema={'type':'object','properties':{
            name:{'type':'string','maxLength':12000,'description':unit}
            for name,unit in task_contract(task_id)[3].items()},
            'required':list(task_contract(task_id)[3]),'additionalProperties':False}
    result={'type':'object','properties':{
        'constants':{'type':'object','additionalProperties':True},
        'steps':{'type':'array','maxItems':64,'items':{'type':'object','properties':{
            'name':{'type':'string'},'expression':{'type':'string','maxLength':12000}},
            'required':['name','expression'],'additionalProperties':False}},
        'outputs':output_schema},
        'required':['outputs'],'additionalProperties':False}
    return result


def project_studio(studio):
    from dataclasses import replace
    from phybench.studio.contracts import function_schema
    from phybench.core.observation_review import schema as review_schema
    from phybench.tasks import get_task
    arithmetic = get_task(studio.task_id).metadata.get('user_arithmetic_protocol') == 'bounded-user-arithmetic-v1'
    tools=[]
    for tool in studio.tools:
        name=tool['name']
        if name in REMOVED_TOOLS or (arithmetic and name == 'calculate'):continue
        if name=='help':
            tool=copy.deepcopy(tool)
            tool['description']='Read the apparatus controls, ranges, units and required output format.'
        elif name=='submit':
            tool=function_schema('submit','Submit the final quantitative scientific model. '+PUBLIC_CONTRACT,
                {'response_model':schema(studio.task_id),'reasoning':{'type':'string'},
                 'observation_review':review_schema(studio.task_id)},('response_model','observation_review'))
        elif name=='state_hypothesis':
            tool=function_schema(name,'Optional scientific notebook.',
                {'statement':{'type':'string'},'prediction':{'type':'string'}},('statement',))
        tools.append(tool)
    if arithmetic:
        from phybench.robot_free.user_arithmetic import calculate_schema
        tools.append(calculate_schema())
    return replace(studio,task_prompt=prompt(studio.task_id),tools=tuple(tools))
