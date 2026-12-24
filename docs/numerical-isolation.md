# 数值轨候选程序隔离

## 环境与运行

外部候选需要 Linux x86_64、Landlock ABI >= 3 和 seccomp。容器共享宿主内核，必须在实际执行节点验证；Windows 可通过 WSL2 调用 Linux 入口。此文档描述运行合同，不声明某台开发机或生产服务器已验收。

Windows PowerShell（先准备定义 `solve(lab)` 的单文件候选）：

```powershell
.\scripts\run_robot_free_local.ps1 -Task circuit `
  -Candidate .\solution.py -Difficulty L1 -Seed 0
```

两层入口均接受 L1–L4，但具体任务只接受其已注册档位，当前辨识实验（包括 circuit）均已注册 L1–L4；实际档位以 catalog 为准。PowerShell 仅作 WSL 转发；本机参数/转发检查不等于 Linux 内核隔离验收。

Linux/WSL：

```bash
bash scripts/run_robot_free_local.sh --task circuit --candidate /path/to/solution.py --difficulty L1 --seed 0
```

脚本默认使用 `$HOME/.local/share/ai4s-experimenter/venv/bin/python`，可通过 `PHYBENCH_LOCAL_PYTHON` 指定其他 Python >= 3.10 解释器。安装 NumPy 和 Pillow 后运行隔离专项检查；环境不足时不得改为无隔离执行。

未指定 Output 时生成独立运行目录；输出必须位于项目 `runs/` 内且不能已存在。候选源码、配置、日志与评分仅供审核，不应作为源码提交。

框架以 `execution_mode=isolated-candidate` 标识外部候选，以 `trusted-reference` 标识内置参考解；两者成绩分别报告。

## 运行接口

现有入口保持不变：

```bash
make robot-free TASK=circuit DIFFICULTY=L3 SEED=0 CANDIDATE=/path/to/solution.py
```

候选仍定义 `solve(lab)`，支持公开工具的位置参数和关键字参数，以及提交工具或返回答案字典。
`lab` 是 JSON 工具代理。环境端从数值 lab 的 `help()` 发现工具白名单，并验证调用签名；
不反射暴露其他 lab 方法，不传递 lab 对象、闭包、pickle、种子、难度或环境输出路径。
工具返回只包含 `{success, message, observation}`；工具异常返回固定英文错误，不转发私有异常文字或堆栈。
发现工具不消耗候选预算，也不额外写入科学轨迹。

候选源码以单文件复制到随机临时目录，固定名称 `solution.py`，不保留原始路径。
全新 Python 解释器使用 `-I -S` 启动，不继承 `PYTHONPATH`、`.pth`、凭据和 `PHYBENCH_*` 环境变量。
标准库与 NumPy 提供计算能力；预加载的 NumPy 不代表可以读取整个第三方包目录。
候选打印不会写入协议或阻塞环境；结果和科学轨迹仍由原 evaluator 和 lab 生成。

## 操作系统边界

候选模块的顶层代码运行之前，可信引导程序必须完成：

- Landlock：默认拒绝文件访问。仅允许临时工作区读写、逐项列出的标准库条目只读，及
  NumPy 包及其自带动态库、`/dev/null`、`/dev/urandom` 只读。不授权整个 `site-packages`、仓库、运行目录或 `/proc`。
- seccomp：x86_64 系统调用白名单，并检查 ABI。禁止网络套接字、进程创建/执行、信号发送、
  ptrace、跨进程读写内存、挂载、命名空间、BPF 和 io_uring；原生扩展与 `ctypes` 同样受限。
- 禁止核心转储和权限提升，关闭继承文件描述符，只保留工具通道及丢弃输出的描述符。
- 限制 CPU 60 秒、地址空间 2 GiB、单文件 16 MiB、文件描述符 64 个；环境端限制墙钟 120 秒、
  工具请求 200 次、单条 JSON 4 MiB。异常退出、超时或超预算终止候选并回收进程和临时目录。

Linux 宿主需支持 Landlock ABI ≥ 3（通常 Linux 6.2 起）与 seccomp，CPU 架构为 x86_64。
容器共享宿主内核；仅升级 Isaac 镜像不能补足宿主能力。Docker/AppArmor/seccomp 策略也必须允许
安装这些限制。标准启动脚本为数值环境容器关闭网络、清除 capabilities 并开启 no-new-privileges。
启动失败会保存 `status=infra_error, valid=false, passed=false`；不会尝试无隔离运行。
候选代码自身的异常、超时和越界预算为候选执行失败，不算隔离设施故障。

内置参考解保留可信执行方式，因为已有参考解使用任务卡声明的特权显示记录；环境不会把任何候选
文件当作参考解导入。正式候选测试必须提供 `CANDIDATE`，检查 `execution_mode`。

## 验证与可比性

`tests/unit/test_numerical_isolation.py` 按各任务注册 catalog 遍历全部已实现档位，覆盖工具发现及 Linux 下的真实跨进程调用（Windows 跳过内核部分），
并实际尝试从候选导入阶段读取配置、源码和父进程环境/内存，通过原生系统调用绕过文件限制，
调用私有工具、联网、创建子进程、退出、超时与超预算；还用公开读数的 circuit 策略遍历注册档位评分。
协议测试直接操纵候选侧通道，验证拒绝 NaN、Infinity 和指数溢出，并检查候选不读回复时的墙钟超时。
Linux 安全测试遇到隔离缺失必须失败；非 Linux 只跳过内核测试，仍验证拒绝不安全回退。

本次没有改变各实验的题面、公开工具、物理状态生成、显示读数或评分公式，因此不升实验科学版本。
执行权限和预算开始被强制执行，旧的同进程候选结果与新结果必须按 `execution_mode` 分开；
历史结果缺少此字段，不能归为 `isolated-candidate`。旧候选如读取 lab 属性或相邻文件，需要改为公开工具调用。
