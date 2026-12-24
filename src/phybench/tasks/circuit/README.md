# Cell EMF and Internal Resistance Identification from Voltage-Current Measurements

`circuit` · 当前版本 `5.8` · 本地开发候选

评测协议 `scientific-result-only-v1`；条件协议 `law-observation-2x2-v1`。本卡含开发者科学设计，不作为模型输入。
注册身份见[当前状态](../../../../docs/current-status.md)，规则见[实验规范](../../../../docs/experiment-spec.md)。

## 类型

identification。四档、cli/visual 双轨。

## 科学问题

Determine the cell electromotive force, zero-current internal resistance, and quantitative electrical response over the available loads.

### 实验出处与参考文献

论文通过电学测量求电池电动势与内阻。任务使用滑动变阻器改变工作点，比较端电压与电流的关系，未沿用论文的数据采集硬件。

- **补充论文**　Ochirbat 等（2026），[Determine the internal resistance and electromotive force (EMF) of alkaline battery by using Raspberry Pi Pico](https://doi.org/10.1088/1361-6552/ae9f0c)，*Physics Education*。
- **补充教材或讲义**　[OpenStax，《University Physics Vol. 2》§10.1，Electromotive Force](https://openstax.org/books/university-physics-volume-2/pages/10-1-electromotive-force)。

## 仪器与工具

| 工具 | 作用 | 数值轨返回 | 视觉轨返回 |
| --- | --- | --- | --- |
| `help` | Read the apparatus controls, ranges, units and required output format. | 当前目标、仪器说明、单位、域与提交格式 | 当前目标、仪器说明、单位、域与提交格式 |
| `state_hypothesis` | 可选科学笔记 | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `set_rheostat` | Move the rheostat slider to the given resistance. Returns both meter close-ups. | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `close_switch` | Close the knife switch and let the needles settle. Returns both meter close-ups. | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `open_switch` | Open the knife switch. Returns both meter close-ups. | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `observe` | Capture an Isaac RGB view of the circuit without changing it. | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `submit` | 提交最终科学结果及必交 observation_review；首次有效提交冻结 | 格式/接收回执，不返回科学验收精度 | 格式/接收回执，不返回科学验收精度 |


当前源合同在 [contract.py](contract.py) 和 [studio.py](studio.py)；最终公共投影在共享 discovery/catalog 入口。
基础科学公式、仪器标定、单位、分度、操作域与真实成品/修复目标可以公开；验收误差公式、数值余量和验证查询选择保持私有。
当前采用 `response_model`：以实际控制量为输入，提交可计算的观测响应。输入、输出、单位和可观测域由 help 说明；不提供隐藏规律族、候选核或专用潜在参数坐标。接受域内科学等价表示。

## 视角

当前仪表视角：`overview`, `voltmeter`, `ammeter`, `rheostat`, `meters`。相应操作及observe读取本局当前采集事件。重看同事件不重抽；独立新采集才产生新显示。数值和视觉场景使用同一受扰显示状态。图像送达记录用于显示/基础设施诊断，不是通过门。

## 题面

> Determine the cell electromotive force, zero-current internal resistance, and quantitative electrical response over the available loads.

四档公共目标与最终结果字段一致。全部任务必交 observation_review；普通测量表、假设、解释与预测仍可选。

## 难度

| 规律维度 | 理想状态 | 真实状态 |
| --- | --- | --- |
| 已知基准 | L1：基准族足够 | L2：同L1科学状态＋稀疏读数异常 |
| 未知结构 | L3：基准族最佳重拟合仍不足 | L4：同L3科学状态＋同类异常 |

### 科学轴

L1/L2：V=E−rI，零电流内阻r与EMF共享。

L3/L4：增加kI²极化项（物理机制：电极高电流非线性极化/浓差损耗），k=4–8 ohm/A；E=1.30–1.62 V，r=.6–3 ohm。

基准族参数按物理意义跨条件共享，不能每条观测独立取参。开发排除设计：跨负载重拟合E/r，排除不变量为跨负载共享 `E, r` 的仿射 `V(I)` 关系，曲率不能由一条直线共同解释。数值排除矩阵和适用范围见[全量科学与验收审查](../../../../runs/experiment-audit-20261124-identification-comprehensive/report.md)；数值多起点优化只证明所列网格/起点范围，不冒称连续域全局唯一性。

### 观测轴

前3次独立带载事件中随机1次电压±.15–.22 V；V网格.01 V，I网格.002 A。科学与显示随机流独立；随机位置不使用隐藏档位作为种子。L1/L2、L3/L4在同seed同动作下真实参数、组成及动力学一致。异常不改变物理终态。L4使用完整未知系统及同类干扰，不收紧预算或阈值。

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

当前比较版本 `5.8`。本轮 L2/L4 改用 `sparse_fault` 持续稀疏调度（前 3 次独立带载必暴露 1 次，其后每 8 次 1 次）。本轮源合同清理和方向提示修复见[审查批次](../../../../runs/public-input-audit-20261203/report.md)。
旧合同和成绩保持原身份；本卡只描述当前状态。CPU 结果、特权显示参考、RTX、人工读图、真实 agent 与发布分层记录。
本轮没有执行 RTX、真实模型、Linux 候选隔离或部署；源合同检查不代表这些层已通过。
