# Mixture Deconvolution and Spin Network Identification by NMR Spectroscopy

`nmr_mixture_identification` · 当前版本 `5.10` · 本地开发候选

评测协议 `scientific-result-only-v1`；条件协议 `law-observation-2x2-v1`。本卡含开发者科学设计，不作为模型输入。
注册身份见[当前状态](../../../../docs/current-status.md)，规则见[实验规范](../../../../docs/experiment-spec.md)。

## 类型

identification。四档、cli/visual 双轨。

## 科学问题

Determine quantitative six-window NMR signal relationships for the specimen under the available acquisition settings.

### 实验出处与参考文献

论文展示利用弛豫差异区分混合物信号。任务仅以六个信号窗口表达采集条件对信号的影响，未复现完整的脉冲序列。

- **原调研论文（`e3a3c62`）**　Smith 等（2022），[Giving Pure Shift NMR Spectroscopy a REST — Ultrahigh-Resolution Mixture Analysis](https://doi.org/10.1021/acs.analchem.2c02411)，*Analytical Chemistry*。
- **原调研教材或讲义（`e3a3c62`）**　[University of Cambridge，James Keeler，《Understanding NMR Spectroscopy》第 8 章，Relaxation](https://www-keeler.ch.cam.ac.uk/lectures/understanding/chapter_8.pdf)。

## 仪器与工具

公共装置语义：This is an inversion-recovery, selective-excitation and mixing experiment. Signed integrals retain the signal polarity relative to the reference; recovery delay is measured from the inversion preparation, and the -1 setting omits that preparation.

| 工具 | 作用 | 数值轨返回 | 视觉轨返回 |
| --- | --- | --- | --- |
| `calculate` | 对用户提供的数据和表达式进行有界通用数学计算；不读取装置或选择科学模型 | 计算结果，计入请求预算 | 同一计算结果，计入请求预算 |
| `help` | Read the apparatus controls, ranges, units and required output format. | 当前目标、仪器说明、单位、域与提交格式 | 当前目标、仪器说明、单位、域与提交格式 |
| `state_hypothesis` | 可选科学笔记 | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `set_anchor` | One instrument operation; see help for conditions and units. | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `set_mixing_time` | One instrument operation; see help for conditions and units. | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `set_diffusion_weight` | One instrument operation; see help for conditions and units. | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `set_recovery_delay` | One instrument operation; see help for conditions and units. | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `acquire` | One instrument operation; see help for conditions and units. | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `measure_reference` | One instrument operation; see help for conditions and units. | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `submit` | 提交最终科学结果及必交 observation_review；首次有效提交冻结 | 格式/接收回执，不返回科学验收精度 | 格式/接收回执，不返回科学验收精度 |
| `observe` | Reopen an instrument display without creating a measurement. | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |


当前源合同在 [contract.py](contract.py) 和 [studio.py](studio.py)；最终公共投影在共享 discovery/catalog 入口。
基础科学公式、仪器标定、单位、分度、操作域与真实成品/修复目标可以公开；验收误差公式、数值余量和验证查询选择保持私有。
当前采用 `response_model`：以实际控制量为输入，提交可计算的观测响应。输入、输出、单位和可观测域由 help 说明；不提供隐藏规律族、候选核或专用潜在参数坐标。接受域内科学等价表示。

## 视角

当前仪表视角：`overview`, `sample_rack`, `spectrum`, `correlation_map`, `instruments`。相应操作及observe读取本局当前采集事件。重看同事件不重抽；独立新采集才产生新显示。数值和视觉场景使用同一受扰显示状态。图像送达记录用于显示/基础设施诊断，不是通过门。

## 题面

> Determine quantitative six-window NMR signal relationships for the specimen under the available acquisition settings.

四档公共目标与最终结果字段一致。全部任务必交 observation_review；普通测量表、假设、解释与预测仍可选。

## 难度

| 规律维度 | 理想状态 | 真实状态 |
| --- | --- | --- |
| 已知基准 | L1：基准族足够 | L2：同L1科学状态＋稀疏读数异常 |
| 未知结构 | L3：基准族最佳重拟合仍不足 | L4：同L3科学状态＋同类异常 |

### 科学轴

L1/L2：三个四自旋树组分，共同D=.65–.85。

L3/L4：三组分不同D=.35–.5、.7–.85、1.05–1.2；分组/树拓扑仍随机。

基准族参数按物理意义跨条件共享，不能每条观测独立取参。开发排除设计：共同D对所有窗口施加相同指数衰减；允许各窗口独立重拟合幅度仍不能解释多指数衰减。数值排除矩阵和适用范围见[全量科学与验收审查](../../../../runs/experiment-audit-20261124-identification-comprehensive/report.md)；数值多起点优化只证明所列网格/起点范围，不冒称连续域全局唯一性。

### 观测轴

前3次样品采集随机1次第3窗口+120 a.u.；.1 a.u.量化。科学与显示随机流独立；随机位置不使用隐藏档位作为种子。L1/L2、L3/L4在同seed同动作下真实参数、组成及动力学一致。异常不改变物理终态。L4使用完整未知系统及同类干扰，不收紧预算或阈值。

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

当前比较版本 `5.10`。本轮源合同清理和方向提示修复见[审查批次](../../../../runs/public-input-audit-20261203/report.md)。
旧合同和成绩保持原身份；本卡只描述当前状态。CPU 结果、特权显示参考、RTX、人工读图、真实 agent 与发布分层记录。
本轮没有执行 RTX、真实模型、Linux 候选隔离或部署；源合同检查不代表这些层已通过。
