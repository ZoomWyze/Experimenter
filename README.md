# AI4S-Experimenter

面向 AI Agent 的物理与化学实验基准。Agent 提出假设、选择实验操作、读取仪器并提交结论；科学模型提供隐藏参数与评分真值，Isaac Sim 负责实验画面。

新开发从 [V2 共享实验室](src/phybench_v2/labs/__init__.py) 的 `open_task_lab` 进入。各题实际求解器见[当前状态](docs/current-status.md)，八项重建实验的装置、结果与验证方法见[SC8 机制说明](docs/sc8-kernel.md)。

## 双轨与难度

- **视觉轨**：通过仪器图像读取刻度、数字、颜色和实验现象。
- **数值轨**：通过数值或文字读取仪器，作为对照。

两轨共享科学模型、隐藏参数和最终结果合同，读数呈现不同。开发规范采用二维分级：L1/L2 为已知规律的理想/真实观测，L3/L4 为未知规律的理想/真实观测。L3 必须排除原模型重新估参后的解释，单纯参数偏移不合规。当前各任务的协议与档位以注册metadata为准；辨识任务的逐项审查见[辨识审计](docs/identification-audit.md)。


## 当前源码范围

注册数量、类型、版本、档位与轨道统一见[生成状态页](docs/current-status.md)，由实际注册表生成。任务卡保留当前科学设计，不用旧批次成绩声明当前验收。注册、CPU、显示oracle、USD、RTX、人工读图、真实agent、Linux隔离和发布分别记录。

```bash
python -m phybench.tasks list
python -m phybench.tasks show titration
python tools/repository/update_current_status.py --check
```

正式中英文名称见[命名清单](docs/experiment-names.md)。

## 安装与检查

需要 Python >= 3.10；科学计算依赖 NumPy、SciPy 和 Pillow，USD 检查另需 usd-core。首次在项目根目录运行：

```bash
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows PowerShell: ./.venv/Scripts/Activate.ps1
python -m pip install -e '.[test]'
python -m phybench.tasks check all --root .
python tools/repository/check_capabilities.py
python tools/repository/check_repository.py --root .
```

Linux/Bash 环境可使用：

```bash
make robot-free-smoke TASK=titration DIFFICULTY=L1
make studio
make test-image
make verify
```

视觉轨需要 NVIDIA GPU、Docker、Isaac Sim 和模型接口配置。外部数值候选隔离需要 Linux x86_64、Landlock ABI >= 3 与 seccomp。详细环境和测试要求见 [开发流程](docs/development.md) 与 [部署说明](docs/deployment.md)。密钥由本地私有配置提供，不能提交。

## 目录与文档

| 路径 | 内容 |
| --- | --- |
| `src/phybench/tasks/<task>/` | 科学模型、评分、双轨工具、任务卡与配置 |
| `src/phybench/` | core、agent、studio、labkit、robot_free 公共框架 |
| `assets/<task>/` | USD、布局、贴图及来源说明；包含运行所需生成资源 |
| `tests/` | 科学模型、工具与框架测试 |
| `tools/`、`scripts/` | 检查、资产生成与评测工具 |
| `deploy/` | Isaac、Studio 与测试环境部署 |
| `docs/` | 现行开发规则与规范，见 [文档索引](docs/README.md) |

运行产物统一写入 `runs/<run-id>/`。保留的 47 段历史 L1 参考演示见 [视频索引](videos/README.md)，随源码及必要资产发布。`runs/`、`outputs/`、临时录像、缓存、私有配置及历史研究/审查报告保留本地。`docs/` 按 `.gitignore` 白名单维护。

## 开发约定

- 一个实验一个目录，框架不增加按任务名分支。
- 真值不得泄漏到公开工具、题面、错误或图像中；模型可见内容使用英文。
- 各已实现档位共享题面、工具及调用预算，两轨仪器读数来源一致。
- 新开发与迁移采用仅最终结果验收：成功=提交有效∧预算合规∧科学结果正确；全部任务四档双轨必交observation_review，其正确性参与科学结果；普通笔记可选。验收精度全部隐藏，行为或画面变更须升版本，旧结果保留历史身份。
- 开发 seed 为 0–999，正式评测从 1000 起；参考解不能替代真实模型验收。
- 提交前按影响范围验证，保留失败证据；通过代码审查与发布检查后再部署。

完整规则见 [实验规范](docs/experiment-spec.md)，新增任务见 [实验接入](docs/adding-an-experiment.md)。

演示叠加层用于资产审阅，不替代真实读图、RTX 或模型矩阵验收。结构与几何检查可使用 `tools/assets/usd_scene_lint.py`、`tools/assets/audit_physical_plausibility.py`。

## 版本保留与恢复

每次发布使用独立 Git 提交和带日期的标签，保留完整提交历史。2026-11-16 更新前的版本标记为 `snapshot-20261116-before`，本次快照为 `snapshot-20261116`。标签固定源码、规范、资产及 L1 视频，不包含本地运行证据和私有配置。

查看与恢复时先保存当前工作区改动，再创建独立恢复目录：

```bash
git fetch origin --tags
git log --oneline --decorate
git worktree add ../AI4S-Experimenter-restore snapshot-20261116
# 恢复更新前的版本时，将标签换为 snapshot-20261116-before
```

后续发布采用新的日期标签；同日多次发布追加 `-02`、`-03`，不覆盖旧标签或强制改写主分支。

## 当前开发目标与协议边界

现行语义以[实验规范](docs/experiment-spec.md)为准，身份以[生成状态页](docs/current-status.md)及注册源码为准。所有实验L1–L4双轨必交observation_review，验收精度私有。任务/公共输入变化升版本并冻结；交接只维护当前入口，历史证据保留在独立runs中。
