# 无机械臂实验（Robot-free）

该目录评测没有机器人操作层时的实验设计和科学推理。工具调用会直接改变装置：例如
滴定实验调用 `add_titrant(1.0)` 后，1.0 mL NaOH 直接从滴定管加入烧杯，不执行 Franka
抓取、IK 或路径规划。所有干预、数值反馈和图像观察仍完整记录在 transcript 中。

所有实验都走这条路径：`make tasks` 列出已注册的实验，`python3 -m phybench.robot_free list`
列出提供了 `robot_free.py` 的实验。

自由落体的数值轨用 `read_trajectory` 公开数值时序。Agent Studio 使用独立 `create_visual_lab()`：
模型只接收渲染画面；内部轨迹只驱动渲染与 evaluator，不能通过工具结果读取。

执行入口是 `phybench.robot_free.runner`，由 `scripts/run_robot_free.sh` 在 Isaac 镜像里调用，
按环境变量里的 task id 自动发现插件。每个实验的工具 API、reference Agent 和评分入口位于
`src/phybench/tasks/<task>/robot_free.py`。

提供 `CANDIDATE=path/to/solution.py` 时，候选模块在受限的独立解释器中执行；`solve(lab)`
签名不变，`lab` 现在是仅提供公开数值工具的远程代理，不提供对象属性、源码、真值或运行目录。
支持 Python 标准库和预加载的 NumPy 计算，候选源码为单文件；不支持读取相邻文件、创建子进程或联网。
默认每个 episode 最多 100 次工具调用、120 秒墙钟时间、60 秒 CPU 时间和 2 GiB 地址空间。
运行宿主需要 Linux x86_64、Landlock ABI ≥ 3 和 seccomp；缺少隔离能力会写入 `infra_error`，
不会执行候选模块。详细说明见 [数值轨隔离](../../../docs/numerical-isolation.md)。

未提供 `CANDIDATE` 时仍运行项目内置的可信参考解，并在结果中标记 `execution_mode=trusted-reference`；
外部候选标记 `execution_mode=isolated-candidate`。参考解结果不能作为外部候选的隔离验证。

## 两阶段执行与三维视频

科学证据与可视化严格分成两阶段：

1. Agent 调用稳定的 coding tools，环境生成 `transcript.jsonl`、`full_result.json`、
   `result.json` 和评分；观察图是否存在取决于具体工具，数值轨不要求生成 SVG。这部分记录是科学事实来源。
2. 可选的 `isaac_video_runner.py` 读取同一份 `full_result.json`，在 Isaac Sim 5.0
   RTX 场景中重放每次直接干预与观测，生成 MP4。渲染阶段不重新采样物理数据，也不会
修改评分。新任务可通过可选的 `phybench.tasks.<task>.isaac_replay` 插件加入视频重放，
无需编辑通用 runner。

这种设计保证视频中的每次干预和测量反馈都能追溯到 Agent 的真实工具
轨迹，而不是另外编排的演示动画。这些场景都声明 `robot_present=false`，不会加载
Franka、IK、抓取器或路径规划器。

```bash
make robot-free-video TASK=refraction SEED=0
make robot-free-video TASK=refraction DIFFICULTY=L3 SEED=0
```

截至 2026-10-16，只有 refraction 提供独立的 `isaac_replay.py`。`make robot-free-all-video`
仍遍历全部数值任务，可能因缺少 renderer 而失败，不能作为全库录像验收入口。
10 个实验的 L1 演示视频使用另一条实时场景工具链 `tools/tasks/record_demo.py`，见 [录像说明](../../../videos/README.md)。

视频运行目录中的新增产物：

- `isaac-overview.mp4`：1280×720 H.264 审阅视频；
- `isaac-scene.usda`：对应的 Isaac Sim 三维场景；
- `video_manifest.json`：任务、帧率、帧数、分辨率和源 episode；
- `isaac-video.log`：headless RTX 渲染日志；
- `dashboard.html`：内嵌视频、评分、已有观察图和工具轨迹。

默认使用 GPU 0；需要换卡时设置 `ISAACSIM_VIDEO_GPU=<index>`。帧率可通过
`PHYBENCH_VIDEO_FPS` 调整，默认 10 fps。

外部候选和 Studio 统一使用每局最多 200 次工具请求；Studio 的默认模型轮次上限也为 200，视觉阅读等附属模型请求单独有界。
`result.json` 也可能含隐藏真值，不能与公共工具 transcript 混为公开数据。环境与检查流程见 [开发流程](../../../docs/development.md)。本地隔离实现尚未部署至已知服务器，且该服务器内核不满足要求，详见 [部署核对](../../../docs/numerical-isolation.md)。
