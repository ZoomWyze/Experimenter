# AI4S-Experimenter 开发流程

当前规则见[实验规范](experiment-spec.md)，注册身份见[生成状态页](current-status.md)。当前入口不保留往轮状态；历史原文已归档。

目前暂停使用 170 服务器的 GPU 0–7，并暂停向其上传或同步项目文件，直至用户明确解除限制。下文的服务器同步与部署步骤适用于限制解除之后。

## 环境

科学模型需要 Python >= 3.10、NumPy、SciPy 和 Pillow。USD 几何检查另需 `usd-core==26.8`，不需要 GPU；真正 RTX 截图需要 NVIDIA GPU、Docker 和匹配的 Isaac 环境。当前项目视觉验收按[实验规范](experiment-spec.md)使用 Isaac Sim 6.0.1 RC.7；默认 Docker 基础镜像标签仍为 `6.0.1`，不等同于验收构建。每批须记录实际完整运行时构建与镜像摘要，RC 结果不得称为正式 6.0.1 验收。USD 结构测试不能代替真实画面检查。

Linux CPU/USD 开发环境示例：

```bash
python3 -m venv .runtime/dev
source .runtime/dev/bin/activate
python -m pip install -e '.[test]'
PYTHONUTF8=1 PYTHONPATH=src:. python -m phybench.tasks check all --root .
PYTHONUTF8=1 PYTHONPATH=src:. python tools/testing/run_unit.py --layer cpu
```

Windows PowerShell：

```powershell
py -3.12 -m venv .runtime/dev
& ./.runtime/dev/Scripts/python.exe -m pip install -e '.[test]'
$env:PYTHONUTF8 = '1'
$env:PYTHONPATH = 'src;.'
& ./.runtime/dev/Scripts/python.exe -m phybench.tasks check all --root .
& ./.runtime/dev/Scripts/python.exe tools/testing/run_unit.py --layer cpu
```

## 开发步骤与边界

1. 从真实 Git checkout 开始，确认工作区已有改动与任务版本。本仓库从本地源码快照初始化，不包含更早的开发历史；检查提交范围、分支和远端状态。
2. 先确定科学合同，再改模型、工具、evaluator 和场景。新任务使用现有脚手架和近似实验台；新增步骤见 [实验接入](adding-an-experiment.md)。框架不增加按任务名判断的分支。
3. 同步 lab 的公开工具白名单、Studio schema、任务卡和 starter。四档公开设定相同，模型可见内容用英文；隐藏状态仅通过合法测量表现。具体合同见 [实验规范](experiment-spec.md)。
4. 先跑定向科学检查，再按影响范围运行共用合同与全库回归。模型、评分、公开题面或画面改变时升任务版本，并说明新旧结果是否可比；同版本也保留源码摘要。
5. 在独立实例验证当前版本的真实图片，确认 Agent 实际收到的图像与仪器记录匹配。工具返回可用、USD 能打开、视频能解码不能替代读数可辨识性验收。
6. 同步现行文档与待办，保存检查日志、输入清单与失败记录。代码审查和发布检查在真实仓库完成，之后才切换服务器发布版本。

`IN_PROGRESS` 只控制部分共用测试，不是生产任务开关；实验数量通过 `python -m phybench.tasks list` 查询，跟踪状态以 `tests/unit/task_status.py` 当前内容为准。被跳过不代表通过。新增实验的 RTX 与模型验收须另行提供当前版本证据。使用 RC 运行时须在本地 `runs/<run-id>/` 记录明确版本覆盖，不等于规范正式版验收通过。

跟踪中的实验可用 `PHYBENCH_CONFORMANCE_TASKS`（逗号分隔任务 ID）显式运行 `tests.unit.test_task_conformance` 与 `tests.unit.test_level_blind`，无需先移出集合。两组检查均通过后才能解除脚手架跟踪；这表示进入默认共享测试，不表示 RTX、真实模型或发布验收完成。

数值模型入口 `tools/evaluation/run_numerical_model.py` 支持显式 `--analysis-policy`。
默认 `baseline` 保留原策略；`domain-model-v1` 增加通用实验分析建议；
`public-review-v1` 在拟提交时最多加入两次基于公开题面、工具和已获观测的同模型复核。
`quantitative-fit-v1` 另提供通用参数拟合、代回观测检查及计算器语法建议，仍不提供装置规律。
`resolution-aware-v1` 增加显示分辨率、误差传播及观测灵敏度建议，仍属开发候选。
`computed-review-v1` 在复核中附加候选模型对已采公开行的实际计算值和显示差，
仅当公开输入/输出字段名精确匹配时计算，不猜字段或单位，不给验收判定。
`standard-optics-v1` 是显式标准光学解题策略，建议用临界角与 Snell 定律测折射率；
这是方法提示干预，必须单列，不可称为无方法提示或全库通用策略的成绩。
`standard-optics-review-v1` 在同一光学方法上加入公开读数可靠性核对和候选复核；
与无复核版本分开统计，不能将单个 L3 成功当作 L4 成功。
复核不访问实验真值、参考解或 evaluator，不执行原提交，不增加采样门；agent 可按原答案提交。
候选策略对四档统一生效，写入请求合同与冻结身份；复核及后续决策的额外模型调用单独计量。
这些是待验证的 agent 策略，不代表已有通过率提升，也不能与 baseline 合并为同一正式成绩或等计算量的模态比较。
使用开发 seed 验证后，正式批次另行冻结，保留全部失败与基础设施尝试。

## 检查分层

插件检查和冻结合同都会检查最终公共输入中的验收精度；发现泄露时直接失败。当前状态检查还会核对全部任务卡正文的当前版本声明及必交可靠性规则，不只检查索引或包含正确版本的一行。新增修改须保留二审反例回归，普通仪器分度、单位、操作域与实际目标仍公开。

| 层次 | 入口与主要证据 | 不能替代的检查 |
| --- | --- | --- |
| 注册与路径 | `make task-check`，或上述 Python 入口 | 工具可调用性、场景正确性 |
| CPU 科学合同 | 实验定向单测、参考矩阵、防猜与难度盲化 | 模型读图、候选隔离 |
| USD | pxr 依赖下的几何、相机与显示绑定检查 | RTX 材质、遮挡与黑帧 |
| Linux 候选 | `test_numerical_isolation.py` 和真实候选 episode | Windows 跳过记录不算通过 |
| GPU | 独立 Isaac 实例，关键操作与全部视角 PNG | 静态布局与参考解分数 |
| 模型 | 冻结协议下双轨试跑与正式矩阵 | oracle 参考解和演示录像 |
| 发布 | `make verify`、代码审查、固定快照与回退检查 | 单独某一层通过 |

先 `make test-image`，再运行 `make unit-cpu` 和 `make unit-isolation`；`make unit` 执行全部测试。源码按目录只读挂载，输出使用 tmpfs，不挂载密钥。`make verify` 依次检查任务、插件能力、Git 发布边界和容器单测，不包含真实截图或模型矩阵。CPU 层明确排除内核专项，不能将 CPU 通过当作隔离通过。直接运行可用 `python tools/testing/run_unit.py --layer cpu` 或 `--layer isolation`。

`.github/workflows/ci.yml` 在 Ubuntu 24.04 / Python 3.12 运行任务、插件、Git 边界以及 CPU/隔离测试。源码快照初始化不代表已有 GitHub CI 执行结果；缺少内核能力时不能跳过专项伪装通过。

## 正式模型采样身份

新正式批次所有模型在数值轨和视觉轨统一使用单次 `max_output_tokens=8192`，视觉读图请求也为 8192。正式预检拒绝不一致的配置；开发运行可独立配置。预算属于冻结模型身份和请求合同，历史批次按原身份保存，不能与新合同合并为同一批次。

数值和视觉决策共用终止边界：最后一轮或最后一次工具请求仅提供 submit，以保留提交机会；多工具响应也不能绕过该限制。未完成的模型响应只进入审计，不执行其中可能不完整的工具调用，也不将其部分输出加入后续历史。无工具调用的续接额度按连续响应计算，在完整工具调用后重置；轮次和工具预算仍为硬上限。模型响应审计记录供应方提供的 finish_reason、stop_reason 和 incomplete_details.reason；供应方未提供时保持空值，不推断。上述行为进入新请求合同和运行身份，不能与旧批次混算；16384 只能在明确标记的独立诊断中使用。

GPT-6-Sol 在 `reasoning_effort=medium` 的评测配置中省略 `temperature` 与 `top_p`，请求体和 benchmark identity 都不包含这两个字段。其他模型/供应方可按显式配置使用采样字段。可选 `api_seed` 仅在目标服务明确支持时填写；所有实际生效设置写入请求审计与 benchmark identity。服务端若拒绝显式配置的参数，按兼容性错误停止，不静默删参后继续。

正式矩阵 v2 要求冻结非空 provider `model_revision`，不接受只填路由别名。部署通过 `OPENAI_MODEL_REVISION` 或 `ANTHROPIC_MODEL_REVISION` 配置预期 revision；每个响应必须返回匹配的 revision/snapshot，或 `model` 字段本身与该精确 revision 相同。缺失或变化时拒绝该正式结果。响应中的 `system_fingerprint` 另行记录为后端指纹，不能代替模型 revision。若网关不透传 immutable revision，则需先升级网关，正式矩阵会在身份预检时停止。数值评测命令默认执行正式模式；seed 0–999 必须显式使用 `--development`，且只在开发模式允许未锁定 revision。

视觉批量读图使用 `all-frames-batched-v6`。确认目标接口与模型支持结构化输出后，可显式设置 `OPENAI_SUPPORTS_JSON_SCHEMA=1` 或 `ANTHROPIC_SUPPORTS_JSON_SCHEMA=1`。Responses 发送 `text.format`（strict JSON Schema），Messages 发送 `output_config.format`；不支持或拒绝时不静默降级。默认关闭能力标志，不能仅凭兼容接口的名称认定网关支持。Schema 只约束 `frames/frame_id/observation/uncertainty`、本批 ID 集合和帧数；观测与不确定度仍为自由文本或 null，顺序与完整性继续本地校验，不纠正或补写科学读数。

两接口均支持 `<PREFIX>_VISUAL_READER_MAX_OUTPUT_TOKENS`（PREFIX 为 OPENAI 或 ANTHROPIC，默认 8192）；读图实际上限取该值与主模型上限的较大者，主决策上限不变。Responses 可单独设置 `OPENAI_VISUAL_READER_REASONING_EFFORT=low` 等受后端支持的值；默认空值沿用主决策 effort，Messages 保留原 thinking 配置。降低读图 effort 是否影响识读质量需另做像素对照，不能用格式测试代替。上述配置进入模型身份与有效请求合同，每次读图的实际 schema、预算、reasoning/thinking 进入传输审计。

每个 `visual_batches/visual-batch-*.json` 的 attempt 现在保存响应文本的审计投影、usage、状态、终止原因、revision/指纹和格式错误类型；原始私有 reasoning 不保存。显式 token 截断标为 `output_limit`，不会把部分 JSON 当完整观测，也不增加整局重试。读图上下文中的任务目标只作数据，最终 `observation_review` 仍由实验 agent 提交。历史批次保持原身份；本地整改不代表已部署或通过真实模型评测。

## 服务器协作与发布

共享服务器先分配独立源码快照、容器名、控制端口、Studio/信令/媒体端口和 GPU，参考 [部署说明](deployment.md)。新代码通过整局并发槽与 runtime 场景租约防止会话互相切场。单个 runtime 仍共享场景，批量评测按任务串行执行；服务状态应在运行前重新核验。

`tools/sync_to_server.ps1` 已改为完整快照上传、逐文件 SHA-256 校验及独立目录解包；任何失败均中止，不覆盖活动源码，不重启服务。用 `-DryRun` 查看范围，`-Python` 指定满足版本要求的解释器。发布目录为 `<RemoteRoot>/releases/<release_id>/source`。冻结后在独立实例验收，再安排可回退的服务切换；内核隔离能力不足时先解决执行节点。

新结果记录执行协议、任务版本、源码/资产摘要、Python/依赖、预算、重试；Studio 另绑定模型请求合同摘要。标准启动脚本记录实际镜像 ID；在上述发布目录运行时自动只读挂载外部 manifest 并记录摘要。缺失项为 null，直接 Python 或 wheel 运行不会虚构镜像与外部资产。实际摘要用于检查运行输入，manifest 本身不代替发布验收。

`runs/`、`.runtime/`、`.secrets/` 与 `.env` 不进入源码发布。result/full_result/trajectory 可能含隐藏真值，公开导出采用字段白名单。密钥不进文档、截图或日志。

同步到服务器时必须显式传入 `-Server`、`-Key` 和 `-RemoteRoot`，不内置个人服务器、账号或密钥文件名。先用 `-DryRun` 确认目标，再生成快照。快照工具的目录归集可能包含本地忽略文件，上传前必须复核 manifest；Git 忽略规则不能代替发布包审核。

## 当前开发目标与协议边界

当前开发规范为**二维分级＋仅最终结果验收**，以[实验规范](experiment-spec.md)与[结果协议](outcome-protocol.md)为权威入口。L1/L2 为已知规律在理想/真实观测下的配对，L3/L4 为未知规律的对应配对；L3 必须在原模型最佳重新估参后仍不能解释一致观测，修正关系通过新条件。

## 正式批处理身份与汇总

`tools/evaluation/formal_50_tasks.json` 是当前正式名单。`run_studio_benchmark.py` 与 PowerShell 入口默认选择名单中的全部 50 项；显式 `--task` / `-Task` 只能取名单的子集。调用按 seed 和档位逐项运行，矩阵计划记录完整笛卡尔积。正式入口默认要求 seed≥1000；开发运行须显式 `--development` 且使用 seed<1000。开发产物使用独立 development schema，禁止作为正式锚点或正式结果续跑。

使用 Make 入口时，通过 `make formal-l1 PROCESS_BASELINE=/path/to/baseline.json` 传入已通过的锚点基线。Studio 使用 `PHYBENCH_ENABLED_TASKS` 启用正式名单中的子集时，启动预检覆盖该子集。

批量启动前先用 `run_studio_benchmark.py --anchor-probe` 分别运行 `buffer_prep/L1`、`buffer_prep/L3`、`venturi_meter_fault_diagnosis/L1` 三个锚点（可再加两个）；每格使用独立输出目录。普通批次必须带 `--process-baseline <baseline.json>`，未带探针标记或可用基线时 runner 会拒绝派发。将三个至五个 `attempt-*/summary.json` 传给 `tools/evaluation/build_process_baseline.py`。它仅在科学结果、必交 `observation_review` 和 usage 遥测均有效时生成可用基线。前 20 个已完成格持续监控平均每次响应的 `reasoning_tokens`、零 reasoning 局比例、平均 `tool_requests` 和未提交比例，触发后写入 `guard-alert.json` 并停止后续派发。锚点和正式任务各自保留独立产物；不要把锚点计入正式矩阵分母。

正式批次使用 `formal-benchmark.v3`。矩阵计划和冻结合同默认读取当前 50 项清单，并拒绝超出名单的正式任务。建局前访问经过认证的 `/api/benchmark-identity`，不创建场景、不调用模型；绑定任务版本/合同、源码、资产、可用镜像与release摘要、依赖、模型实际配置和请求合同。未配置镜像/release摘要保留null，不虚构生产验收。创建session时服务端再核对，模型请求和保存结果前继续检查；身份信息只供管理和私有审计，不发送给参评模型。`formal_matrix.py audit` 按计划内冻结的任务身份重建矩阵。若需独立校验覆盖范围，使用 `--task-file` 传入批次原名单。按原版本重跑实验时仍需使用对应发布快照。

断点续跑必须匹配整个身份、任务顺序、seed、档位、模型选择、固定开场、重试策略和客户端源码摘要；旧v2批次缺身份时拒绝续跑，另建批次并保留历史。科学失败不重新抽局，网络不确定时重连原session。批次表直接保留 `scientific_result_correct`、`complete_task_success`、`budget_compliant`；未提供的科学布尔为null，不能由passed推测。

截图保留原文件和原hash，发送模型前仅编码解码后的PNG像素，移除EXIF/XMP/文本块及尾随数据；另记实际发送hash。工具内部异常和耗时仅保留在审计，不作为模型观测。模型可见的正常仪器错误仍由公开工具合同说明。

这些本地检查不代表已执行真实RTX、真实agent或正式seed。
