"""Exercise the staged task-identity branch checker independently."""
from tools.repository.task_branch_guard import find_branches


def test_detects_direct_and_aliased_task_conditions():
    source = '''\
SELECTED = {'alpha', 'beta'}
COPY = SELECTED
if task_id == 'alpha': pass
while task_id in COPY: break
value = 1 if task_id == 'beta' else 0
match task_id:
    case 'alpha': pass
'''
    assert find_branches(source, {'alpha', 'beta'}) == [
        (3, ('alpha',)), (4, ('alpha', 'beta')),
        (5, ('beta',)), (7, ('alpha',)),
    ]


def test_does_not_report_ordinary_values_or_non_branch_literals():
    source = '''\
task_name = 'alpha'
def describe():
    return 'beta'
if status == 'ready': pass
'''
    assert find_branches(source, {'alpha', 'beta'}) == []
