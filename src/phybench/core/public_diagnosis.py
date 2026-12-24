"""Neutral public diagnosis names; quantitative relationships still identify the specimen.

An alternative to the known reference is named ``other`` without giving a
candidate mechanism. Native mechanism names remain private model identities.
"""
import copy
import importlib
from collections.abc import Mapping
import re

class _Alternatives(Mapping):
    def __getitem__(self, task_id):
        if not isinstance(task_id, str):
            raise KeyError(task_id)
        name = 'phybench.tasks.' + task_id + '.public_diagnosis'
        try:
            module = importlib.import_module(name)
        except ModuleNotFoundError as exc:
            if exc.name in (name, 'phybench.tasks.' + task_id):
                raise KeyError(task_id) from exc
            raise
        try:
            return module.ALTERNATIVE
        except AttributeError as exc:
            raise KeyError(task_id) from exc

    def __iter__(self):
        from phybench.tasks import BUILTIN_TASKS
        for task_id in BUILTIN_TASKS.ids():
            try:
                self[task_id]
            except KeyError:
                continue
            yield task_id

    def __len__(self):
        return sum(1 for _ in self)


ALTERNATIVES = _Alternatives()


def label(task_id,value):
    names=ALTERNATIVES.get(task_id,('',()))[1]
    return 'other' if isinstance(value,str) and value in names else value


def same(task_id,submitted,actual):
    return label(task_id,submitted)==label(task_id,actual)


def answer(task_id,value):
    result=copy.deepcopy(value)
    field=ALTERNATIVES.get(task_id,('',()))[0]
    if isinstance(result,dict) and field in result:result[field]=label(task_id,result[field])
    return result


def project(task_id,value):
    if isinstance(value,dict):return {k:project(task_id,v) for k,v in value.items()}
    if isinstance(value,(list,tuple)):
        return type(value)(project(task_id,v) for v in value)
    if isinstance(value,str):
        for name in ALTERNATIVES.get(task_id,('',()))[1]:
            value=re.sub(r'(?<![A-Za-z0-9_])'+re.escape(name)+r'(?![A-Za-z0-9_])','other',value)
    return value


PUBLIC_HELP = ('Use the listed known-reference diagnosis when it describes the original apparatus; '
               'otherwise report other. No alternative mechanism is specified. The complete original '
               'quantitative relationship is required in every case, together with the actual product '
               'or repair goal and observation_review.')
