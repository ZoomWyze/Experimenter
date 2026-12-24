# 部署

部署脚本面向 Linux/Bash、Docker 和 NVIDIA GPU。正式视觉轨使用 Isaac Sim 6.0.1 RC.7 RTX。
Windows CPU 开发与测试前置条件见 [development.md](development.md)。每一次运行都要保留其实际镜像与运行时版本；
当前默认镜像标签为 `nvcr.io/nvidia/isaac-sim:6.0.1`。启动后读取容器内 `/isaac-sim/VERSION` 并记录镜像摘要。正式评测冻结实际 RC.7 构建，历史结果保留各自的运行时身份。

wheel 包内含任务 JSON 配置与 Studio 静态文件，并通过干净安装检查验证数值配置加载与 HTTP 资源。
GPU 运行仍需要完整源码发布包中的外部资产、部署脚本与 Isaac 运行时。

## 配置

已获授权使用上海服务器 `192.168.1.34`（`sh-office-192.168.1.34-3090`）进行 BenchTop/PhyBench 开发、视觉渲染核验与视觉轨部署/评测。启动任何工作负载前须核查显存、利用率和 compute/graphics 进程，优先空闲卡（仅在余量充足时共享），Docker 须使用选定 GPU UUID（`--gpus device=<UUID>` 与 `NVIDIA_VISIBLE_DEVICES=<UUID>`，禁用 `--gpus all`），新 CPU 容器使用 `NVIDIA_VISIBLE_DEVICES=void` 且不申请 GPU，不得停止或改动其他用户的既有服务。在上海节点上如需从 0–3 等卡位中选择空闲卡，可在部署前设置 `PHYBENCH_ALLOWED_GPU_INDICES`（如 `0-7` 或 `0-3`）；未设置时 `deploy/lib/select-gpu.sh` 默认仍限定物理 GPU `4-7`。

北京 `117.50.205.170`（`bj-4090-170-wyz`）当前仍暂停使用物理 GPU 0–7，也暂停上传或同步项目文件、发布快照和评测产物。用户明确解除限制后才可恢复该节点部署，具体规定见 [AGENTS.md](../AGENTS.md)。以下 170 节点 GPU 配置说明适用于限制解除之后。

把 `.env.example` 复制为 `.env`，只修改与宿主相关的值：容器名、镜像、公网地址、TCP/UDP 端口和所使用的 GPU。
北京服务器 `117.50.205.170` 当前禁止 BenchTop/PhyBench GPU 工作与项目文件同步。若用户日后明确解除限制，常设分配为物理 GPU 4–7，仍须按下文流程检查资源并绑定所选 UUID。上海服务器 `192.168.1.34` 已获准用于视觉开发、渲染核验与部署评测，可按需从物理 GPU 0–7 中选择空闲卡。两台主机都必须先检查显存、利用率和计算/图形进程，容器只暴露选定 GPU UUID，CPU 容器使用 `NVIDIA_VISIBLE_DEVICES=void`。双 worker 在获准运行时绑定物理 GPU 4 和 5。不得干预其他用户服务。模型凭据放在 `.secrets/`：

```bash
mkdir -p .secrets && chmod 700 .secrets
cp deploy/agent-studio/openai.env.example .secrets/openai.env
chmod 600 .secrets/openai.env
```

`ISAACSIM_HOST` 填浏览器访问服务器所用的地址（公网地址或 VPN 地址）；查看器与 Isaac 视频流都按该地址构建。

WebRTC 查看器镜像只需构建一次，`make studio` 在其之上再构建 Studio 查看器：

```bash
docker build -t phybench-web-viewer:1.14.2 deploy/web-viewer
```

`.secrets/anthropic.env` 的 Anthropic 配置是可选的。`.secrets/studio.env` 保存 Studio 访问令牌，
在首次启动时自动创建。

若使用 OpenAI 兼容 API，请按
[`deploy/agent-studio/openai.env.example`](../deploy/agent-studio/openai.env.example)
修改 `.secrets/openai.env`：`OPENAI_BASE_URL` 选择端点，`OPENAI_API_KEY` 保存其密钥，
`OPENAI_MODEL` 选择模型。`OPENAI_MAX_REQUEST_BYTES=16000000` 限定完整序列化后的 Responses 请求体大小，
包括 base64 图像、instructions、tools 与历史。`OPENAI_MAX_MODEL_IMAGES=0` 表示默认发送全部采集到的画面；
取正值才显式启用均匀抽样。传输层始终保留当前与历史图像消息。若请求体超出预算，
客户端会压缩内嵌图像，而不删除任何帧或文本。

每接入一个网关，都要先核对其实际限制再决定请求预算；413 属于上游拒绝，
仅更换模型名称不能证明网关能容纳更大的请求体。

## 生命周期

```bash
make studio          # Isaac Sim 服务 + Studio Web + 查看器
make studio-status
make studio-stop
make isaac-status    # 仅 Isaac Sim 服务
make isaac-stop
```

`make studio` 先按 `.env` 指定的 GPU 启动 Isaac Sim 服务（`deploy/isaac-webrtc/start.sh`），等其报告就绪后再启动
Studio 与查看器容器。执行协议 `ai4s-experimenter.episode.v2` 把每局限制在 200 次已尝试的工具请求，
其中包含无效调用与 submit。决策请求与底层传输都不做任何自动重试；视觉读取批次另有下文描述的有限重试次数。
额外的模型轮次上限 `PHYBENCH_STUDIO_MAX_TOOL_ROUNDS` 由启动脚本转发；触及任一上限却尚未提交时，
会保存一条失败的终止结果。单次采集最多等待 15 s 让 PNG 完整写盘（`PHYBENCH_STUDIO_CAPTURE_WRITE_TIMEOUT_S`），
一次控制请求最多等待 300 s 完成其整段采集（`PHYBENCH_STUDIO_CONTROL_CAPTURE_TIMEOUT_S`）。
Isaac 运行时与 Studio 服务端都读取该变量，因此要在 `make studio` 之前写进 `.env` 或环境里；
GPU 繁忙，或用 `tools/tasks/record_demo.py` 录制较长的回放序列时应上调。回放序列逐帧渲染，
按 GPU 负载不同约每帧 0.5–3.5 s。
Studio 默认端口是 `8098`；本次核查的共享实例使用回环端口 `18099`（`PHYBENCH_STUDIO_PORT`）、
控制端口 `49220` 与查看器端口 `18213`。本地浏览器端口 `18199` 是隧道入口，不是服务端的 Studio 端口。
针对该实例，在 Windows 命令提示符下执行下面的命令，并替换实际的 SSH 密钥与账号：

```bat
ssh -i "%USERPROFILE%\.ssh\<key-name>" -o IdentitiesOnly=yes -N -L 18199:127.0.0.1:18099 <user>@<server>
```

保持隧道开启，直接使用本地 18199 端口上已有的令牌认证链接。令牌在服务器的 `.secrets/studio.env` 中，
不要写入文档或共享日志。默认端口的实例则改为转发到远端 `127.0.0.1:8098`。

服务器运行目录、容器、端口、GPU绑定和健康状态每次只读实时核验，不在当前规范中保存已过期的部署快照。

Isaac 服务使用宿主网络模式，因此不需要 Docker 的 `-p` 映射。但上游路由器或安全组仍必须放行所配置的
TCP 信令端口与 UDP 媒体端口。首次启动通常约需五分钟。

## 开发实例

Isaac 启动脚本会先删除所选名字的容器再重建。在共享主机上验证改动时，
要使用独立的源码快照、互不重复的 Isaac/查看器/Studio 容器名，以及空闲的控制、信令、流、Studio 与查看器端口。
隔离实例示例见 [adding-an-experiment.md](adding-an-experiment.md)。用毕显式停止这些独立实例，
不要复用生产环境的命名。

## 评测边界

正式视觉轨开放评测前，按[实验规范](experiment-spec.md#3-公共输入与两轨)审计实际生效的启动参数、环境变量、配置覆盖项及已注册工具。确认所有特权 `oracle` 调试路径均已关闭，并记录部署标识和审计结论。配置变更后重新审计。

`deploy/agent-studio/start.sh` 在启动 Isaac/Studio 服务前以 `NVIDIA_VISIBLE_DEVICES=void` 启动一次性能力审计容器，挂载本次源码、工具与资产，复核当前启用实验的模型可见工具和最终公共合同，并拒绝启用的 `PHYBENCH_*ORACLE*`、`*TRUTH*` 或 `*DEBUG*` 覆盖项。审计失败会中止部署。每次通过该启动器部署或更新时均重新执行；正式矩阵仍须在建局前核对实际 Studio benchmark identity 和 8192 token 请求合同。

Studio 现在默认使用固定开场、且不允许操作员追加指示的基准会话；交互式会话仍单独保留。
在线目录会声明这是固定开场，页面也提供模式开关。
当前源码会为未提交的回合以及基础设施失败保存终止结果。最终总结阶段的失败只记录一条警告并保留科学结果；
缺少必需产物才判定为基础设施失败，同时仍保留已提交的科学结果。

当前 Studio 在会话创建期间以及整局回合中都占用并发额度。运行时授予可续期的场景租约，并拒绝过期的会话/任务命令。
Studio 与运行时必须一起升级：旧运行时无法确认所有权，因此新版 Studio 会拒绝启动模型。
单个运行时仍然只共享一个场景，所以批量回合是串行执行的。两个服务上要设置一致的
`PHYBENCH_ENABLED_TASKS` 值来选取已验证的场景。

外部数值候选程序要求 Linux x86_64、Landlock ABI >= 3 与 seccomp。实际执行宿主机要独立于
Studio/Isaac 部署另行验证。

`make verify` 覆盖任务路径、插件能力、Git 发布检查和容器内单元测试；它**不**包含真实 GPU 截图，
也不包含模型评测矩阵。CPU 的 USD 测试需要 usd-core 26.8 或已初始化的 Kit 环境；
隔离候选测试需要带 Landlock ABI >= 3 与 seccomp 的 Linux x86_64，即使在容器内也一样。
见 [numerical-isolation.md](numerical-isolation.md)。

先 `make test-image` 再 `make unit`；测试镜像安装 usd-core 26.8，并以 `isaac-sim` 用户运行。
`make unit-cpu` 显式排除内核安全测试；`make unit-isolation` 在受支持的宿主机上执行该模块。
源码挂载为只读，输出使用 tmpfs，且不挂载任何密钥。镜像内的裸 Python 仍然没有 pxr，请使用测试镜像。

数值脚本使用调用者的 UID/GID 加上补充组 1234，以访问 mode-750 的 `/isaac-sim` 并写出归属于用户的输出，
同时禁用网络、剥离 capabilities 并启用 no-new-privileges。更换 Isaac 基础镜像时必须重新验证该组。
