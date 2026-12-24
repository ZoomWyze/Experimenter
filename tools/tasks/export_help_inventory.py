"""Export actual public help replies without running measurements or a renderer."""

from __future__ import annotations

import argparse
import hashlib
import importlib
import json
import re
import sys
import tempfile
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    from phybench.tasks import BUILTIN_TASKS
    from phybench.robot_free.plugins import get_robot_free_plugin
    # Initialize catalog before task-owned studio modules to avoid circular discovery.
    from phybench.studio.catalog import _task_contract_prompt

    names = dict(re.findall(
        r"\| `([^`]+)` \| \[([^\]]+)\]",
        (ROOT / "docs/experiment-names.md").read_text(encoding="utf-8"),
    ))
    records = []
    with tempfile.TemporaryDirectory(prefix="phybench-help-") as temporary:
        for task in BUILTIN_TASKS.values():
            plugin = get_robot_free_plugin(task.id)
            studio = importlib.import_module(f"phybench.tasks.{task.id}.studio").STUDIO
            levels = list(task.metadata.get("difficulties", ("L1", "L2", "L3")))
            record = {
                "task_id": task.id, "name_zh": names.get(task.id, task.title),
                "title": task.title, "version": task.metadata.get("version"),
                "task_type": task.metadata.get("task_type"),
                "seed": 0, "levels": levels, "tracks": {},
            }
            for track, factory in (("cli", plugin.create_lab), ("visual", plugin.create_visual_lab)):
                replies = {}
                if factory is None:
                    raise RuntimeError(f"{task.id} has no {track} factory")
                for level in levels:
                    lab = factory(seed=0, difficulty=level,
                                  output_dir=Path(temporary) / task.id / track / level)
                    reply = lab.help()
                    if not reply.get("success"):
                        raise RuntimeError(f"help failed: {task.id}/{track}/{level}: {reply}")
                    replies[level] = reply
                record["tracks"][track] = {
                    "help_by_level": replies,
                    "identical_across_levels": len({json.dumps(value, sort_keys=True) for value in replies.values()}) == 1,
                }
            contract = _task_contract_prompt(task.id, studio.task_prompt)
            record["visual_task_prompt_separate_from_help"] = studio.task_prompt + (
                "\n\nPublic evidence contract:\n" + contract if contract else ""
            )
            record["submit_schema_separate_from_help"] = next(tool for tool in studio.tools if tool["name"] == "submit")
            source_files = list((ROOT / task.package_dir).glob("*.py"))
            source_files += list((ROOT / task.config_dir).glob("*.json"))
            record["source_sha256"] = {
                file.relative_to(ROOT).as_posix(): hashlib.sha256(file.read_bytes()).hexdigest()
                for file in sorted(source_files)
            }
            records.append(record)
    output = {
        "generated_at": datetime.now(timezone(timedelta(hours=8))).isoformat(),
        "scope": "Current local registered source; actual fresh-lab help() calls; seed=0; both tracks; all declared difficulties. No remote deployment or rendering verified.",
        "task_count": len(records),
        "type_counts": dict(Counter(row["task_type"] for row in records)),
        "help_call_count": sum(len(track["help_by_level"]) for row in records for track in row["tracks"].values()),
        "all_help_identical_across_levels": all(track["identical_across_levels"] for row in records for track in row["tracks"].values()),
        "experiments": records,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    raw = [
        "# 全部实验 help 实际返回原文", "",
        "本文件由 `tools/tasks/export_help_inventory.py` 实际调用生成。范围为本地当前源码、seed=0、两轨、L1/L2/L3；未查询服务器部署。",
        "每轨三个难度返回完全相同时仅展示 L1，其余原文保存在同名 JSON。独立 task_prompt 和提交 schema 属于补充材料，不计入 help 返回。", "",
    ]
    for index, record in enumerate(records, 1):
        raw.extend([f"## {index:02d}. {record['name_zh']}", "",
                    f"任务 ID：`{record['task_id']}`；版本：`{record['version']}`。", ""])
        for track, data in record["tracks"].items():
            replies = data["help_by_level"]
            selected = {next(iter(replies)): next(iter(replies.values()))} if data["identical_across_levels"] else replies
            for level, reply in selected.items():
                raw.extend([f"### {track} 轨 help（{level}）", "", "```json",
                            json.dumps(reply, ensure_ascii=False, indent=2), "```", ""])
        raw.extend(["<details>", "<summary>补充：独立视觉任务描述（不是 help 返回）</summary>", "",
                    record["visual_task_prompt_separate_from_help"], "", "</details>", "",
                    "<details>", "<summary>补充：submit 工具 schema（不是 help 返回）</summary>", "",
                    "```json", json.dumps(record["submit_schema_separate_from_help"], ensure_ascii=False, indent=2),
                    "```", "", "</details>", ""])
    args.output.with_suffix(".raw.md").write_text("\n".join(raw), encoding="utf-8")
    print(json.dumps({key: value for key, value in output.items() if key != "experiments"}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
