# Membrane Transport Parameter and Pressure History Identification

`membrane_transport_identification` · 当前版本 `5.7` · 本地开发候选

评测协议 `scientific-result-only-v1`；条件协议 `law-observation-2x2-v1`。本卡含开发者科学设计，不作为模型输入。
注册身份见[当前状态](../../../../docs/current-status.md)，规则见[实验规范](../../../../docs/experiment-spec.md)。

## 类型

identification。四档、cli/visual 双轨。

## 科学问题

Determine quantitative collected-water and permeate-conductivity relationships for the membrane under the available operating histories.

### 实验出处与参考文献

综述给出膜传输的溶解扩散框架。任务同时考察产水量和透过液电导，膜面浓差极化与历史效应采用简化描述。

- **补充论文**　Wijmans & Baker（1995），[The solution-diffusion model: a review](https://doi.org/10.1016/0376-7388(95)00102-i)，*Journal of Membrane Science*。
- **原调研教材或讲义（`e3a3c62`）**　[MIT 2.500，Membrane Processes](https://ocw.mit.edu/courses/2-500-desalination-and-water-purification-spring-2009/5e2210679016a54e809d4c6029945534_MIT2_500s09_read19.pdf)。

## 仪器与工具

| 工具 | 作用 | 数值轨返回 | 视觉轨返回 |
| --- | --- | --- | --- |
| `help` | Read the apparatus controls, ranges, units and required output format. | 当前目标、仪器说明、单位、域与提交格式 | 当前目标、仪器说明、单位、域与提交格式 |
| `state_hypothesis` | 可选科学笔记 | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `calculate` | Scientific calculator using only supplied numbers. calculate(steps), 1..24 named expressions evaluated in order, no saved state. Each step has name and expression. Expressions support numbers, rectangular lists, prior step names, + - * / ** @, indexing/slices, pi, and abs,sqrt,exp,log,log10,sin,cos,tan,sum,mean,min,max,clip,dot,transpose,stack,concat,solve,lstsq. min/max/sum reduce an array; stack/concat take one list of arrays. solve(A,b) solves a square linear system; lstsq(A,b) solves only the supplied linear system. No imports, attributes, loops, specimen access, automatic nonlinear fitting or measurements. Finite arrays only: at most 4096 elements and 128 per axis. | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `install_coupon` | Discard used membrane and install an identical fresh coupon with zero pressure history. | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `load_feed` | Discard remaining feed and install a certified 600mL standard bottle. | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `set_pressure` | Set hydraulic pressure without resetting membrane history. | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `set_crossflow` | Set feed crossflow velocity without resetting membrane history. | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `acquire` | Advance a timed collection and record integrated water and salt measurements. | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `observe` | Capture current apparatus without advancing physical time. | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `submit` | 提交最终科学结果及必交 observation_review；首次有效提交冻结 | 格式/接收回执，不返回科学验收精度 | 格式/接收回执，不返回科学验收精度 |


当前源合同在 [contract.py](contract.py) 和 [studio.py](studio.py)；最终公共投影在共享 discovery/catalog 入口。
基础科学公式、仪器标定、单位、分度、操作域与真实成品/修复目标可以公开；验收误差公式、数值余量和验证查询选择保持私有。
当前采用 `response_model`：以实际控制量为输入，提交可计算的观测响应。输入、输出、单位和可观测域由 help 说明；不提供隐藏规律族、候选核或专用潜在参数坐标。接受域内科学等价表示。

## 视角

当前仪表视角：`overview`, `pressure_flow`, `chemistry_balance`, `response_plot`, `membrane_cell`。相应操作及observe读取本局当前采集事件。重看同事件不重抽；独立新采集才产生新显示。数值和视觉场景使用同一受扰显示状态。图像送达记录用于显示/基础设施诊断，不是通过门。

## 题面

> Determine quantitative collected-water and permeate-conductivity relationships for the membrane under the available operating histories.

四档公共目标与最终结果字段一致。全部任务必交 observation_review；普通测量表、假设、解释与预测仍可选。

## 难度

| 规律维度 | 理想状态 | 真实状态 |
| --- | --- | --- |
| 已知基准 | L1：基准族足够 | L2：同L1科学状态＋稀疏读数异常 |
| 未知结构 | L3：基准族最佳重拟合仍不足 | L4：同L3科学状态＋同类异常 |

### 科学轴

L1/L2：平稳solution-diffusion/film模型，chi=tau=0。

L3/L4：不可逆压力历史状态z，chi=.025–.045 /bar，tau=.35–.75 min；A0=1.8–2.8，B0=.25–.45，k0=16–30。

基准族参数按物理意义跨条件共享，不能每条观测独立取参。开发排除设计：相同控制条件、不同高压前史有不同通量，任何平稳A/B/k重拟合仍前史无关。数值排除矩阵和适用范围见[全量科学与验收审查](../../../../runs/experiment-audit-20261124-identification-comprehensive/report.md)；数值多起点优化只证明所列网格/起点范围，不冒称连续域全局唯一性。

### 观测轴

前3次采集随机1次渗透侧电导+.18；体积/电导统一.001量化。科学与显示随机流独立；随机位置不使用隐藏档位作为种子。L1/L2、L3/L4在同seed同动作下真实参数、组成及动力学一致。异常不改变物理终态。L4使用完整未知系统及同类干扰，不收紧预算或阈值。

四档已接入metadata、模型/配置、两轨构造及Studio选择器。参考策略是可行路径，不是agent必须遵循的步骤。[参考策略边界与审查结果](../../../../runs/experiment-audit-20261124-identification-comprehensive/report.md)单独记录L4。

## 通过要求

必填公开字段：`response_model`, `observation_review`, `decision_summary`。各字段的公开格式以当前 submit schema 为准。

当前采用 `response_model`：以实际控制量为输入，提交可计算的观测响应。输入、输出、单位和可观测域由 help 说明；不提供隐藏规律族、候选核或专用潜在参数坐标。接受域内科学等价表示。

observation_review 缺失/格式错误时提交无效且不冻结；错误可靠性判断或定位使科学结果不合格。
无不可靠读数时用 consistent 和空 readings；否则按公开标识及测量量定位。没有最低采集数或指定验证路径。
实际成品或修复不合格仍失败。正确结果可无普通测量表/假设/预测；可选普通笔记不影响成功。

`complete_task_success = valid_submission AND budget_compliant AND scientific_result_correct`。
200 次工具请求包含错误、help、观察与 submit；首次有效提交冻结。科学数值必须为有限 JSON 数字。
score 为成功 0/1 镜像；evidence_sufficient=null/not_assessed；基础设施失败单列 infra_error。
当前私有判据以 [evaluator.py](evaluator.py) 及其共享结果验证器为准，不复制到模型题面、schema、help 或错误中。

## 可比性说明

当前比较版本 `5.7`。本轮源合同清理和方向提示修复见[审查批次](../../../../runs/public-input-audit-20261203/report.md)。
旧合同和成绩保持原身份；本卡只描述当前状态。CPU 结果、特权显示参考、RTX、人工读图、真实 agent 与发布分层记录。
本轮没有执行 RTX、真实模型、Linux 候选隔离或部署；源合同检查不代表这些层已通过。
