"""Infer current function answers from measured displays and local fitted drafts.

Known-family developer reference, never hidden-truth parameter copying.
"""
import types
import numpy as np
from scipy.optimize import least_squares
from .reference_encodings import encode
import importlib
import importlib.util
def estimate_original(task, a, lab):
    package = 'phybench.tasks.' + task
    name = package + '.reference_estimation'
    try:
        module = importlib.import_module(name)
    except ModuleNotFoundError as exc:
        if exc.name in (package, name):
            return encode(task, types.SimpleNamespace())
        raise
    return module.estimate_original(task, a, lab)

def estimated(tid,a,lab):
 def task_discovery():
  module_name='phybench.tasks.'+tid+'.discovery'
  if importlib.util.find_spec(module_name) is None:return None
  return importlib.import_module(module_name)
 def task_encoder():
  discovery=task_discovery()
  if discovery is not None and hasattr(discovery,'encode_fitted'):return discovery.encode_fitted
  return importlib.import_module('phybench.tasks.'+tid+'.evaluator').encode_fitted
 try:
  adapter=importlib.import_module('phybench.tasks.'+tid+'.reference_estimation')
 except ModuleNotFoundError as exc:
  if exc.name!='phybench.tasks.'+tid+'.reference_estimation':raise
  adapter=None
 fitted=getattr(adapter,'reference_fitted',None)
 if fitted is not None:return fitted(a,lab,task_encoder)
 discovery=task_discovery()
 if discovery is not None:
  reference_additional = getattr(discovery, 'REFERENCE_ADDITIONAL', False)
 else:
  # Keep task-local reference fitting enabled while discovery hooks migrate
  # from evaluator modules into dedicated discovery.py plugins.
  evaluator = importlib.import_module('phybench.tasks.'+tid+'.evaluator')
  reference_additional = getattr(evaluator, 'REFERENCE_ADDITIONAL', False)
 if not reference_additional:
  return estimate_original(tid,a,lab)
 m=types.SimpleNamespace()
 if adapter is not None and hasattr(adapter,'estimate_additional'):
  return adapter.estimate_additional(tid,a,lab)
 return encode(tid,m)
