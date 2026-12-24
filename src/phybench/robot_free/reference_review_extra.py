"""Dispatch optional task-owned supplemental reference reviews."""
import importlib

class _CustomGrouping:
    def __contains__(self, task_id):
        module = _task_module(task_id)
        return bool(module is not None and getattr(module, 'CUSTOM_GROUPING', False))


CUSTOM = _CustomGrouping()


def _task_module(task_id):
    package = 'phybench.tasks.' + task_id
    name = package + '.reference_review_extra'
    try:
        return importlib.import_module(name)
    except ModuleNotFoundError as exc:
        if exc.name in (package, name):
            return None
        raise


def supplement(lab, draft, remember, add):
    module = _task_module(lab.task_id)
    if module is not None:
        return module.supplement(lab, draft, remember, add)
