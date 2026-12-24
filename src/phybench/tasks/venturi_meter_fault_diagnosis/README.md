# Pressure Measurement Fault Diagnosis in Venturi Flowmeters

venturi_meter_fault_diagnosis 当前 V2 开发模型已重建。请按 [SC8 传压管泄漏与入口损失机制与验证边界](../../../../docs/sc8-kernel.md#venturi_meter_fault_diagnosis) 复核现行机制；下文描述注册版身份。


`venturi_meter_fault_diagnosis` · 当前版本 `5.8` · 本地开发候选

评测协议 `scientific-result-only-v1`；条件协议 `law-observation-2x2-v1`。本卡含开发者科学设计，不作为模型输入。
注册身份见[当前状态](../../../../docs/current-status.md)，规则见[实验规范](../../../../docs/experiment-spec.md)。

## 类型

diagnosis。四档、cli/visual 双轨。

## 科学问题

Diagnose and restore a Venturi pressure measurement channel using independent pressure and flow instruments. Report the original fault, flow-pressure calibration, equilibrium transfer curve and response time. Restore the actual healthy channel.

### 实验出处与参考文献

论文考察文丘里管几何与流出系数。任务将差压读数与独立集液计时结果对照，另设测压通道的故障和修复。

- **补充论文**　Reader-Harris 等（2001），[Discharge coefficients of Venturi tubes with standard and non-standard convergent angles](https://doi.org/10.1016/s0955-5986(01)00007-3)，*Flow Measurement and Instrumentation*。

## 仪器与工具

| 工具 | 作用 | 数值轨返回 | 视觉轨返回 |
| --- | --- | --- | --- |
| `help` | Return the public task, controls, ranges, units, and tool contract. | 当前目标、仪器说明、单位、域与提交格式 | 当前目标、仪器说明、单位、域与提交格式 |
| `state_hypothesis` | 可选科学笔记 | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `set_flow` | Set the flow control without advancing time. | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `wait` | Advance the pressure channel without acquiring a new display. | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `acquire` | Acquire independent working, reference and timer displays. | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `collect` | Collect water for an independent volume/time flow measurement. | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `record_diagnosis` | Optional diagnosis notebook, without evidence validation or commitment. | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `zero_meter` | Subtract correction_pa from the zero at zero flow; no diagnosis prerequisite. | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `replace_line` | Replace the pressure line at zero flow, without a diagnosis prerequisite. | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `lock_repair` | Optionally lock subsequent interventions. | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `observe` | Capture an instrument view without advancing time. | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `submit` | 提交最终科学结果及必交 observation_review；首次有效提交冻结 | 格式/接收回执，不返回科学验收精度 | 格式/接收回执，不返回科学验收精度 |


当前源合同在 [contract.py](contract.py) 和 [studio.py](studio.py)；最终公共投影在共享 discovery/catalog 入口。
基础科学公式、仪器标定、单位、分度、操作域与真实成品/修复目标可以公开；验收误差公式、数值余量和验证查询选择保持私有。
当前采用任务原生最终结果字段。实际成品、修复状态及必要初始结论由私有 evaluator 验收；不以可选自报数值替代真实终态。

## 视角

| 视角 | 当前显示与限制 |
| --- | --- |
| overview | 全台概览；不作为精度依据 |
| instruments | 装置/事件显示或组合视图；同源事件，不新采集 |
| working_gauge | working_pa / Pa, elapsed_s / s |
| reference_gauge | reference_pa / Pa |
| collection_cylinder | volume_ml / mL |
| timer | collection_s / s |
| valve | 装置/事件显示或组合视图；同源事件，不新采集 |

数字面板只取当前已经量化/受扰的公开显示事件。电流表新增deflection_meter；pH新增PrecisionPH；酶促/反应器数字表保留完整当前trace。CPU纹理排版检查不代表真实RTX像素通过。

## 题面

> Diagnose and restore a Venturi pressure measurement channel using independent pressure and flow instruments. Report the original fault, flow-pressure calibration, equilibrium transfer curve and response time. Restore the actual healthy channel.

四档公共目标与最终结果字段一致。全部任务必交 observation_review；普通测量表、假设、解释与预测仍可选。

## 难度

异常时序已改为独立确定性流：每 8 次新采集中恰有 1 次受扰，首组的受扰采集落在前 3 次；位置随 seed/仪器流变化，回看不重抽。L2/L4 同类同强度；新采集有正常对照。此描述取代旧任务卡中的 8%/12%/25% 独立触发概率。

| 规律维度 | 理想：无额外误差 | 真实：稀疏显示误差 |
| --- | --- | --- |
| 已知规律 | L1 | L2 |
| 未知结构 | L3 | L4 |

| 档位 | 真实科学系统 | 观测 |
| --- | --- | --- |
| L1 | 精确Q控制、独立参考dp=aQ+bQ²；一阶工作通道加常零偏。 | 正常分辨率/量化 |
| L2 | 同seed L1，同参数/样品/动力学/资源 | 8%新工作压力事件±100..180Pa；参考不扰动。 |
| L3 | 平衡传递新增正/负二次或三次项（物理机制：湍流/可压缩性引起的压差传函非线性偏离）；排除不变量为跨流量共享增益/零偏/tau 仿射平衡曲线，重拟合仍失配。 | 正常量化，无额外误差 |
| L4 | 同seed L3，同未知科学系统 | 8%新工作压力事件±100..180Pa；参考不扰动。 |

同seed同动作L1/L2、L3/L4科学配对，观测随机流与科学流独立；原事件回看固定，新独立采集可恢复正常。四档共用题面、工具/schema、必要结果、100请求预算和结果分支容差。资源和安全约束来自装置，不是效率/操作路线评分。

流量标定Q∈[0,2]L/min；工作通道dp∈[0,2500]Pa，不把两个域混用。

完整参数分布、未知变体、重拟合排除与精度推导见[开发说明](docs/developer.md)。当前L3/L4开发科学证书、四档数值/显示oracle、异常固定/恢复、两轨盲化与实际预算范围见[本次报告](../../../../runs/experiment-audit-20261124-diagnosis-deep-five/report.md)。这些是环境质量验收，不是参评agent最低采集/重复/预测门。

## 通过要求

必填公开字段：`fault`, `a_pa_per_l_min`, `b_pa_per_l_min_squared`, `initial_tau_s`, `channel_coefficients`, `decision_summary`, `observation_review`。各字段的公开格式以当前 submit schema 为准。

当前采用任务原生最终结果字段。实际成品、修复状态及必要初始结论由私有 evaluator 验收；不以可选自报数值替代真实终态。

observation_review 缺失/格式错误时提交无效且不冻结；错误可靠性判断或定位使科学结果不合格。
无不可靠读数时用 consistent 和空 readings；否则按公开标识及测量量定位。没有最低采集数或指定验证路径。
实际成品或修复不合格仍失败。正确结果可无普通测量表/假设/预测；可选普通笔记不影响成功。

`complete_task_success = valid_submission AND budget_compliant AND scientific_result_correct`。
200 次工具请求包含错误、help、观察与 submit；首次有效提交冻结。科学数值必须为有限 JSON 数字。
score 为成功 0/1 镜像；evidence_sufficient=null/not_assessed；基础设施失败单列 infra_error。
当前私有判据以 [evaluator.py](evaluator.py) 及其共享结果验证器为准，不复制到模型题面、schema、help 或错误中。

## 可比性说明

当前比较版本 `5.8`。本轮源合同清理和方向提示修复见[审查批次](../../../../runs/public-input-audit-20261203/report.md)。
旧合同和成绩保持原身份；本卡只描述当前状态。CPU 结果、特权显示参考、RTX、人工读图、真实 agent 与发布分层记录。
本轮没有执行 RTX、真实模型、Linux 候选隔离或部署；源合同检查不代表这些层已通过。
