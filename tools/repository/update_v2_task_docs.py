"""Generate public V2 task pages from the V2 identity and solver registry."""
from __future__ import annotations

import ast
import json
from pathlib import Path

from phybench_v2.labs import open_task_lab
from tools.repository.update_current_status import ROOT, documents, task_identities


def render():
    identities = {item["id"]: item for item in json.loads(
        (ROOT / "src/phybench_v2/data/task_identities.json").read_text(encoding="utf-8"))}
    task_docs = json.loads((ROOT / "src/phybench_v2/data/task_documentation.json").read_text(encoding="utf-8"))
    generated = documents()
    pages = {}
    for task in task_identities():
        item = identities[task.id]
        metadata = item["metadata"]
        row = next(line for line in generated["docs/current-status.md"].splitlines()
                   if line.startswith(f"| [{task.id}]"))
        solver = row.rsplit("|", 2)[1].strip().replace("../src/", "../../src/")
        module = solver[solver.index("](") + 2:-1]
        source = ROOT / module.removeprefix("../../")
        tree = ast.parse(source.read_text(encoding="utf-8"))
        solver_name = solver[1:solver.index("]")]
        model_summary = next((ast.get_docstring(node) or "" for node in tree.body
                              if isinstance(node, ast.ClassDef) and node.name == solver_name), "")
        if not model_summary:
            model_summary = "V2 注册求解器通过共享实验室接口提供本任务的当前实现。"
        with open_task_lab(task.id, seed=0, difficulty="L1") as lab:
            help_result = lab.dispatch("help")
            if not help_result.get("success") or not isinstance(help_result.get("result"), dict):
                raise ValueError(f"{task.id}: V2 public help is unavailable")
            public_help = help_result["result"]
            task_tools = lab.public_setup().get("tools", [])
        goal = str(public_help.get("goal", ""))
        instructions = str(public_help.get("instructions", ""))
        documentation = task_docs[task.id]
        scientific_background = documentation["scientific_background"] or (
            "当前尚未迁入独立科学问题说明。请依据 V2 求解器和公开合同补齐科学问题与依据。")
        title = documentation["title"]
        pages[f"docs/v2_tasks/{task.id}.md"] = f"""# {title}（{task.id}，V2）

该页描述当前 V2 注册任务的实现入口与公共评测合同。身份以 V2 快照和正式 50 题清单为准。

| 项目 | 当前值 |
| --- | --- |
| 任务类型 | {metadata['task_type']} |
| 注册版本 | {metadata['version']} |
| V2 求解器 | {solver} |
| V2 模块 | [{module.rsplit('/', 1)[-1]}]({module}) |
| 档位 | L1、L2、L3、L4 |
| 轨道 | cli、visual |
| 评测合同 | {metadata['evaluation_protocol']} |
| 复核合同 | {metadata['observation_review_protocol']} |

## 当前实现边界

运行时入口由 `phybench_v2.labs.open_task_lab` 分派。执行记录须同时标明本页注册版本、V2 内核版本、实际求解器与源码摘要。任务科学机制、公开操作和结果字段以链接的 V2 求解器及其注册合同为准。所有轨道和档位都必须提交 `observation_review`。私有验收精度不得进入题面、工具帮助或错误信息。

## V2 求解器说明

{model_summary}

## V2 公开目标与操作

**目标**：{goal}

**公开操作说明**：{instructions}

**V2 工具入口**：{", ".join(f"`{tool}`" for tool in task_tools)}

## 科学目标与依据

以下目标和依据已复制到 V2 自有文档数据，保留作科学来源线索。历史版本的模型和交互合同不定义当前 V2 行为。正式评测前，应以 V2 求解器、当前公开合同和匹配版本的独立证据核实本节内容。

{scientific_background}

## 迁移状态

本页包含早期任务材料迁入的科学目标摘要和 V2 当前实现入口。运行只依赖 `phybench_v2` 注册表、求解器及内核；早期任务包不会作为 V2 的运行依赖。
"""
    index = "# V2 任务说明\n\n以下 50 页按正式任务身份生成。每页列出注册版本、V2 求解器、档位、轨道和复核合同。\n\n"
    for task in task_identities():
        index += f"- [{task.id}]({task.id}.md)\n"
    pages["docs/v2_tasks/README.md"] = index
    return pages


def update(*, check=False):
    stale = []
    for relative, content in render().items():
        path = ROOT / relative
        if check:
            if not path.is_file() or path.read_text(encoding="utf-8") != content:
                stale.append(relative)
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
    if stale:
        raise ValueError("Stale V2 task pages: " + ", ".join(stale))


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    update(check=args.check)
    print("V2 task pages verified" if args.check else "V2 task pages generated")
