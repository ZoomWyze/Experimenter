"""Find registered task identities used in shared-layer branch conditions.

This checker is staged until existing branches have been migrated. It reports
both direct literals and simple aliases for literal collections; task-owned
modules are intentionally outside the scanned roots.
"""
from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCAN_ROOTS = (
    'src/phybench/core', 'src/phybench/robot_free',
    'src/phybench/studio', 'tools/evaluation',
)


def find_branches(source: str, task_ids: set[str]) -> list[tuple[int, tuple[str, ...]]]:
    """Return branch locations and registered IDs appearing in conditions."""
    tree = ast.parse(source)
    # Resolve simple literal aliases, including aliases declared inside a
    # function. Treating names conservatively also catches shadowed constants.
    aliases: dict[str, set[str]] = {}
    assignments = [node for node in ast.walk(tree) if isinstance(node, (ast.Assign, ast.AnnAssign))]
    changed = True
    while changed:
        changed = False
        for node in assignments:
            value = node.value
            if value is None:
                continue
            found = {part.value for part in ast.walk(value)
                     if isinstance(part, ast.Constant) and isinstance(part.value, str)
                     and part.value in task_ids}
            for part in ast.walk(value):
                if isinstance(part, ast.Name):
                    found.update(aliases.get(part.id, ()))
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            for target in targets:
                if isinstance(target, ast.Name):
                    old = aliases.setdefault(target.id, set())
                    if not found <= old:
                        old.update(found)
                        changed = True

    violations = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.If, ast.IfExp, ast.While)):
            condition = node.test
        elif isinstance(node, ast.match_case):
            condition = node.pattern
        else:
            continue
        found = {part.value for part in ast.walk(condition)
                 if isinstance(part, ast.Constant) and isinstance(part.value, str)
                 and part.value in task_ids}
        for part in ast.walk(condition):
            if isinstance(part, ast.Name):
                found.update(aliases.get(part.id, ()))
        if found:
            violations.append((condition.lineno, tuple(sorted(found))))
    return sorted(violations)


def main() -> int:
    from phybench.tasks import BUILTIN_TASKS

    task_ids = set(BUILTIN_TASKS.ids())
    count = 0
    for directory in SCAN_ROOTS:
        for path in sorted((ROOT / directory).rglob('*.py')):
            for line, names in find_branches(path.read_text(encoding='utf-8'), task_ids):
                print(f'{path.relative_to(ROOT)}:{line}: {", ".join(names)}')
                count += 1
    print(f'{count} task-specific branch conditions')
    return int(count != 0)


if __name__ == '__main__':
    raise SystemExit(main())
