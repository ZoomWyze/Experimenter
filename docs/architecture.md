# AI4S-Experimenter 架构

当前规则见[实验规范](experiment-spec.md)，注册身份见[生成状态页](current-status.md)。

## 目录

```text
src/phybench/
├── core/          TaskSpec / TrackSpec / TaskRegistry，与具体实验无关
├── agent/         模型接入：Responses / Messages 传输、ToolCall / ToolResult 协议
├── studio/        Agent Studio：Web 服务、会话、Isaac 运行时、回放
├── labkit/        共享的网格、USD、贴图、实验室家具（laboratory/instrument_rack/reagent_racks）与精密硬件工具
├── robot_free/    数值轨的通用 lab 基类、runner 和视频重放宿主
├── tasks/<task>/  一个实验
assets/<task>/     该实验的贴图和 USD 布局导出（layouts/），供审阅，运行时不加载
tests/unit/        每个实验一个 test_<task>*.py，另有框架测试
deploy/            agent-studio/ 与 isaac-webrtc/ 服务
tools/             资产导出、演示录制、看板、仓库与任务检查
scripts/           run_robot_free.sh 等由 Makefile 调用的启动脚本
docs/              本文档、实验规范、新增实验、部署
videos/l1/         精选 L1 参考演示视频与 manifest
runs/              本地运行产物（git 忽略）
```

## 一个实验目录

```text
src/phybench/tasks/<task>/
├── README.md       唯一当前任务卡：固定八章，含最终结果合同与版本边界
├── spec.py         唯一发现入口，导出 TASK: TaskSpec
├── model.py        隐藏的物理或化学模型（真值只在这里和 evaluator 里）
├── robot_free.py   公共 lab：工具函数、scene_state()、参考解、evaluate_episode
├── evaluator.py    按metadata协议验收；两条轨道共用
├── contract.py     任务自己的题面、公开仪器合同与私有提交/验收参数
├── studio.py       视觉轨的任务提示和 Function schema，导出 STUDIO
├── isaac_scene.py  实时 Isaac 场景，导出 create_scene(context)
├── isaac_replay.py （可选）离线 MP4 重放，导出 render_episode(runtime, episode)
├── assets.py       （新建实验台时）<Task>Bench：程序化生成的几何体、材质和机位
├── textures.py     （可选）程序化贴图，在 Isaac 镜像里生成
├── visual.py       （可选）离线或测试用的渲染
├── configs/        各难度的非密钥配置
├── starters/       参评 Agent 的模板：cli/（数值轨）、visual/（视觉轨）
└── scripts/        （可选）该实验专用的 Isaac 录制、展示脚本
```

注册表自动发现 `spec:TASK`；Agent Studio 自动发现 `studio:STUDIO`；Isaac 运行时自动发现
`isaac_scene:create_scene`；数值轨 runner 自动发现 `robot_free:create_lab / reference_solve /
evaluate_episode`；布局导出按约定找 `assets:<Task>Bench`；演示录制读 `robot_free:DEMO_SHOTS`。
新增实验不需要修改任何中央列表，步骤见 `docs/adding-an-experiment.md`。

这些是分别发现的能力，不是一次注册自动获得全部能力。`task-check` 只验证 spec 的路径存在，
不校验实际可调用性、工具白名单或运行产物。当前只有 refraction 提供独立的 `isaac_replay.py`；
`make robot-free-all-video` 通过 `list --capability replay` 仅选择支持离线录像的插件，当前为 refraction。
L1 演示另由 `tools/tasks/record_demo.py` 驱动实时场景，两者不要混淆。

`tests/unit/task_status.py` 的 `IN_PROGRESS` 只控制共用测试。生产任务由
`PHYBENCH_ENABLED_TASKS` 显式选择，空值启用全部，未知或重复 ID 拒绝；Studio 与 Isaac 应配置一致。
`make plugin-check` 检查公开工具、schema 签名和场景入口。任务选择不等于进程隔离；选中场景共享 runtime，插件加载异常仍可能影响启动。

## 任务逻辑归属

每个任务插件负责自己的真值、科学结果检查和私有观测定位。`core/measurement_diagnosis.py` 通过 `private_measurement_targets()` 请求任务定位器。

响应模型的公开合同、私有查询、真值与科学检查由任务插件提供；通用入口负责表达式运行和结果汇总。迁移已有实现时保留旧合同快照，并比较迁移前后的同输入结果、有效性和公开投影。

## 两条轨道

| | 数值轨 | 视觉轨 |
| --- | --- | --- |
| 入口 | `make robot-free TASK=<task>` → `phybench.robot_free.runner` | `make studio` → Agent Studio + Isaac |
| 读数工具返回 | 数值读数和文字描述 | 渲染出的仪器 RGB 图像 |
| 共享 | 科学问题、隐藏参数与生成方式、操作工具、仪器显示事件（正常量化及真实档的局部读数误差）、evaluator 和通过阈值 | 同左 |

数值轨的代码、命令和运行产物沿用 robot_free 这个名字，`result.json` 里的 track id 是 `robot-free-coding`。
spec 中轨道 id 为 `cli` / `visual`，Studio 正式结果为 `benchmark-studio`，交互结果为 `interactive-studio`；统计时需明确映射，旧结果不能自动归为正式模式。

两轨读取同一受扰动、量化的显示事件；数值不得返回更精细或无异常真值。普通笔记中的读数偏差仅作诊断；必交observation_review的正确性参与最终科学结果验收。验收精度不进入任何模型可见输入。

新协议由 core/result_only.py 验最终结果；core/outcomes.py 与 scoring.py 保留旧协议入口。系统提示、数值适配、UI 和看板按 metadata 分派，不能仅检查旧 scientific-outcome-v1。任务版本、协议与源码摘要共同区分结果。

科学模型由 Python 计算，Isaac 场景用于呈现仪器和运动，不意味着评分来自实时 PhysX 求解。
视觉参考解允许读取任务卡声明的特权显示记录，其通过率不代表模型已读懂图像。

## 执行合同与场景归属

- `core/execution.py` 定义 `ai4s-experimenter.episode.v2`：每局最多 200 次工具请求，包含无效调用、批量调用中的每一项、submit 和 `review_visual_frames`。Studio 另有模型轮数上限，默认 200，可由 `PHYBENCH_STUDIO_MAX_TOOL_ROUNDS` 配置。
- Studio 默认正式模式使用固定英文开场和单次启动，禁止人工续问；交互模式单独统计。
- 未提交或预算耗尽保存 failed；API、控制、截图或必要产物失败为 infra_error。提交后总结失败保留科学结果并记警告；产物失败嵌套保留原科学结果。`missing_artifacts()` 检查必要文件，JSON 按单文件原子替换，不是跨文件事务。
- 创建会话和运行 episode 共用并发槽；整局持有 runtime 场景租约。工具和释放须匹配 session_id 与 task，旧 runtime 未确认租约时拒绝启动。租约默认 600 秒无续期过期，是本机控制通道的归属机制，不是身份认证。

## 视觉读图与重试层次

当前视觉协议为 `all-frames-batched-v6`：默认选取全部捕获帧，每批最多 2 张，由同一配置模型读图；决策历史保留逐帧 observation/uncertainty 文本，原图存盘并可按 frame_id 复查。读图结果来自模型，不是仪器真值。

决策请求最多允许 2 次暂时性故障重试，底层传输重试为 0；读图批次分别允许最多 2 次暂时性故障重试和 2 次格式重试，每次均留审计记录。格式纠错只修结构和帧 ID，不修正科学读数；格式耗尽记为模型接口失败，不据此整场重跑。批量运行器还可在 episode 之外重建基础设施失败的会话。因此不能把当前系统描述为所有层次均零重试；比较结果时应同时检查执行协议和读图策略指纹。

## 真值隔离

隐藏参数只存在于环境和 evaluator 中。Isaac 渲染器通过本机通道接收私有状态（lab 的 `scene_state()`），
只按它画图、不算结果；模型只能收到公共工具的返回值和显式捕获的图像。视觉轨不得把数值轨的数组当作捷径返回。

当前源码已实现以下隔离路径，详见 [数值隔离说明](numerical-isolation.md)。

本地数值轨的外部候选文件在全新解释器进程里运行，仅持有 JSON 工具代理。真实 lab、隐藏随机状态和
evaluator 留在环境进程；候选进程在导入候选代码前安装 Landlock 文件白名单和 seccomp 系统调用白名单，
不能读取运行目录、源码、`config.env` 或其他进程的内存与环境。环境端只分发 `help()` 公布的数值工具。
隔离不可用的 episode 标为 `infra_error`，不回退。内置参考解是明确标记的可信开发校验入口，
可使用任务卡声明的特权显示记录，不属于候选提交。详见 [数值轨隔离](numerical-isolation.md)。

## 运行产物

运行生成物写进 `runs/<run-id>/`，不进入源码目录和 Git。贴图、审阅布局及精选演示视频有各自的资产目录。
Shell 启动脚本生成 `config.env`，记录 task、track、seed、难度和镜像等；直接 Python runner 不保证生成它。
以下是各入口可能产物的并集，具体以 spec 和实际 runner 为准：

```text
config.env  stdout.log  result.json  full_result.json  transcript.jsonl
trajectory.jsonl  trajectory_manifest.json  agent_input.json  frames/
dashboard.html  replay.html
```

Agent Studio 以 `trajectory.jsonl` 为唯一事实源：每个事件带严格递增序号，包含非密钥的模型
契约、逐轮请求、公开推理摘要、函数调用与返回、图像相对路径及 SHA-256、评分和最终回答。
`replay.html` 按事件序号离线回放。私有或加密的思维链不读取、不保存。

轨迹是会话事件的审计源，科学评分仍由 lab 的 episode 与 evaluator 生成。图像摘要不能证明整个运行可复现：
新结果和 Studio manifest 已记录源码树、资产树、请求合同、依赖、镜像 ID 和外部发布 manifest 的摘要；缺失项为 null。标准启动脚本挂载外部资产和 manifest，直接 Python/wheel 运行不保证具有这些输入。摘要不能替代科学复现与视觉验收。

`result.json` 和 `full_result.json` 均可能含隐藏真值；trajectory/replay 也可能含难度和评分。
这些文件属于审核者资料，不能原样输入参评 Agent 或直接对外发布。

## 部署边界

wheel 已包含任务 JSON、任务卡和 Studio 静态资源，并提供干净安装检查 `tools/testing/check_wheel.py`。GPU 场景仍依赖完整仓库的外部 assets 和 Isaac 环境。
开发流程与检查环境见 [开发流程](development.md)。发布工具上传完整快照到独立目录，校验逐文件摘要且不自动重启服务。服务仍通过 bind mount 读取发布目录，不应原地逐文件覆盖活动源码。

## 注册和正式评测名单

`src/phybench/tasks/*/spec.py` 注册可发现的任务插件。注册表示代码可被发现，不表示进入当前正式评测。唯一正式名单是 `tools/evaluation/formal_50_tasks.json`。正式数值/视觉 runner、formal matrix planner、合同冻结和当前状态生成器共同读取该名单；新增任务只有经明确更新该清单才进入正式范围。历史批次保留原名单及其版本身份。

## 检查入口

```bash
make tasks          # 列出已注册实验
make task-check     # 检查每个实验 spec 引用的路径都存在
make unit           # 单元测试（Isaac 镜像内）
make repo-check     # 发布边界检查
```

新增实验的步骤见 `docs/adding-an-experiment.md`。

## 当前开发目标与协议边界

当前开发规范为**二维分级＋仅最终结果验收**，以[实验规范](experiment-spec.md)与[结果协议](outcome-protocol.md)为权威入口。L1/L2 为已知规律在理想/真实观测下的配对，L3/L4 为未知规律的对应配对；L3 必须在原模型最佳重新估参后仍不能解释一致观测，修正关系通过新条件。
