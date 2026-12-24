# 项目交接入口

只维护当前执行入口，不保存历史状态或待办快照。

- 新开发统一使用 `phybench_v2.labs.open_task_lab`。按[求解器清单](docs/current-status.md)查实际入口，八项重建任务见[机制与验证](docs/sc8-kernel.md)。保留在用的注册求解器、正式评测和渲染依赖。
- 当前规则：[实验规范](docs/experiment-spec.md)。170 服务器物理 GPU 0–7 暂停使用，暂停向该服务器上传或同步项目文件，直至用户明确解除限制。全部实验必交 observation_review，所有验收精度隐藏，默认完整 L1–L4。
- 当前任务数量、版本、协议和档位：[生成状态页](docs/current-status.md)。来源是实际注册spec.py，不在本页手填。
- 开始修改前核对适用AGENTS.md、git status、任务卡和实际源码；保留已有工作树改动。
- 新增/迁移：[接入指引](docs/adding-an-experiment.md)；环境和检查：[开发流程](docs/development.md)；服务器：[部署](docs/deployment.md)。
- 正式范围以 `tools/evaluation/formal_50_tasks.json` 为准。修改任务身份后运行 `python tools/repository/update_current_status.py`，交接前运行其 `--check`；冻结合同默认使用当前50项，可用 `--tasks` 指定其中的子集。
- 结果正确性、显示oracle、USD、真实RTX、人工读图、真实agent、Linux隔离和发布分别记录。旧版本通过率、参考演示或本地CPU通过不能代表当前版本真实验收。
