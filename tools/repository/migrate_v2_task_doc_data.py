"""Copy legacy task titles and scientific question text into V2-owned data."""
from __future__ import annotations

import json
import re
from pathlib import Path

from tools.repository.update_current_status import ROOT, task_identities


def migrate():
    result = {}
    for task in task_identities():
        path = ROOT / "src/phybench/tasks" / task.id / "README.md"
        title = task.id
        summary = ""
        if path.is_file():
            source = path.read_text(encoding="utf-8")
            title = next((line[2:].strip() for line in source.splitlines()
                          if line.startswith("# ")), task.id)
            lines = source.splitlines()
            headings = [(i, line[3:].strip().lower()) for i, line in enumerate(lines)
                        if line.startswith("## ")]
            start = next((i for i, heading in headings
                          if "科学问题" in heading or "scientific question" in heading), None)
            end = next((i for i, heading in headings if start is not None and i > start
                        and ("仪器与工具" in heading or "apparatus and tools" in heading)), None)
            if start is not None:
                stop = end if end is not None else next(
                    (i for i, _ in headings if i > start), len(lines))
                summary = "\n".join(lines[start:stop]).strip()
        result[task.id] = {"title": title, "scientific_background": summary}
    destination = ROOT / "src/phybench_v2/data/task_documentation.json"
    destination.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return destination, len(result), sum(bool(v["scientific_background"]) for v in result.values())


if __name__ == "__main__":
    path, count, with_summary = migrate()
    print(f"Migrated {count} V2 task titles, {with_summary} scientific summaries to {path.relative_to(ROOT)}")
