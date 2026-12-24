"""Resolve task-owned developer reference encoders."""
import importlib


def _module(task_id):
    package = 'phybench.tasks.' + task_id
    name = package + '.reference_encoding'
    try:
        return importlib.import_module(name)
    except ModuleNotFoundError as exc:
        if exc.name in (package, name):
            raise KeyError(task_id) from exc
        raise


def encode_original(task_id, model):
    module = _module(task_id)
    try:
        implementation = module.encode_original
    except AttributeError as exc:
        raise KeyError(task_id) from exc
    return implementation(model)


def encode(task_id, model):
    return _module(task_id).encode(model)
