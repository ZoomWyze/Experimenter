# RC Circuit Fault Diagnosis and Repair Validation

`rc_circuit_fault` · 当前版本 `7.9` · 本地开发候选

评测协议 `scientific-result-only-v1`；条件协议 `law-observation-2x2-v1`。本卡含开发者科学设计，不作为模型输入。
注册身份见[当前状态](../../../../docs/current-status.md)，规则见[实验规范](../../../../docs/experiment-spec.md)。

## 类型

diagnosis。四档、cli/visual 双轨。

## 科学问题

Diagnose the original RC circuit, quantify capacitance, leakage current and parasitic measurement or connector effects, and restore the actual circuit to its healthy operating state.

### 实验出处与参考文献

两篇论文分别讨论电容放电时间与绝缘漏电。任务将电容、漏电和测量支路置于同一诊断环境，未假定某种具体材料缺陷。

- **补充论文**　Cleveland & Hirschi（1979），[Discharge time for a capacitor](https://doi.org/10.1119/1.11927)，*American Journal of Physics*。
- **补充论文**　Teverovsky（2014），[Insulation Resistance and Leakage Currents in Low-Voltage Ceramic Capacitors With Cracks](https://doi.org/10.1109/tcpmt.2014.2318178)，*IEEE Transactions on Components, Packaging and Manufacturing Technology*。

## 仪器与工具

| 工具 | 作用 | 数值轨返回 | 视觉轨返回 |
| --- | --- | --- | --- |
| `help` | Return the public task, controls, ranges, units, and tool contract. | 当前目标、仪器说明、单位、域与提交格式 | 当前目标、仪器说明、单位、域与提交格式 |
| `state_hypothesis` | 可选科学笔记 | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `reset_capacitor` | Drain through 100 ohm for 5 s and isolate. | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `select_resistor` | Select and measure the isolated resistor. | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `set_source` | Set and measure supply while isolated. | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `start_cycle` | Start charge or discharge. | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `wait` | Advance time and acquire; zero is a fresh sample. | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `replace_component` | Replace an isolated component; at most two distinct components, no diagnosis prerequisite. | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `start_validation` | Optionally lock subsequent repairs. | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `observe` | Replay current instrument RGB view. | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `submit` | 提交最终科学结果及必交 observation_review；首次有效提交冻结 | 格式/接收回执，不返回科学验收精度 | 格式/接收回执，不返回科学验收精度 |


当前源合同在 [contract.py](contract.py) 和 [studio.py](studio.py)；最终公共投影在共享 discovery/catalog 入口。
基础科学公式、仪器标定、单位、分度、操作域与真实成品/修复目标可以公开；验收误差公式、数值余量和验证查询选择保持私有。
当前采用任务原生最终结果字段。实际成品、修复状态及必要初始结论由私有 evaluator 验收；不以可选自报数值替代真实终态。

## 视角

| 视角 | 当前显示与限制 |
| --- | --- |
| overview | 全台概览；不作为精度依据 |
| voltmeter | supply_v / V, capacitor_v / V, elapsed_s / s |
| resistance_meter | resistance_ohm / ohm |
| circuit | 装置/事件显示或组合视图；同源事件，不新采集 |
| instruments | 装置/事件显示或组合视图；同源事件，不新采集 |

数字面板只取当前已经量化/受扰的公开显示事件。电流表新增deflection_meter；pH新增PrecisionPH；酶促/反应器数字表保留完整当前trace。CPU纹理排版检查不代表真实RTX像素通过。

## 题面

> Diagnose the original RC circuit, quantify capacitance, leakage current and parasitic measurement or connector effects, and restore the actual circuit to its healthy operating state.

四档公共目标与最终结果字段一致。全部任务必交 observation_review；普通测量表、假设、解释与预测仍可选。

## 难度

异常时序已改为独立确定性流：每 8 次新采集中恰有 1 次受扰，首组的受扰采集落在前 3 次；位置随 seed/仪器流变化，回看不重抽。L2/L4 同类同强度；新采集有正常对照。此描述取代旧任务卡中的 8%/12%/25% 独立触发概率。

| 规律维度 | 理想：无额外误差 | 真实：稀疏显示误差 |
| --- | --- | --- |
| 已知规律 | L1 | L2 |
| 未知结构 | L3 | L4 |

| 档位 | 真实科学系统 | 观测 |
| --- | --- | --- |
| L1 | 共享常数R/C/G、传感器零偏和接触电阻；标准旁路支路可区分本体/接触。 | 正常分辨率/量化 |
| L2 | 同seed L1，同参数/样品/动力学/资源 | 8%新电容电压事件±0.04..0.08V；不改变真实轨迹。 |
| L3 | 电压二次漏电（物理机制：介质/保护器件非线性漏导）使同时间跨供电响应不再仿射；排除不变量为跨供电电压响应的仿射比例性。 | 正常量化，无额外误差 |
| L4 | 同seed L3，同未知科学系统 | 8%新电容电压事件±0.04..0.08V；不改变真实轨迹。 |

同seed同动作L1/L2、L3/L4科学配对，观测随机流与科学流独立；原事件回看固定，新独立采集可恢复正常。四档共用题面、工具/schema、必要结果、100请求预算和结果分支容差。资源和安全约束来自装置，不是效率/操作路线评分。

V∈[0,4]V；有限单故障电路有效模型，不概括全部实际电气故障。

完整参数分布、未知变体、重拟合排除与精度推导见[开发说明](docs/developer.md)。当前L3/L4开发科学证书、四档数值/显示oracle、异常固定/恢复、两轨盲化与实际预算范围见[本次报告](../../../../runs/experiment-audit-20261124-diagnosis-deep-five/report.md)。这些是环境质量验收，不是参评agent最低采集/重复/预测门。

## 通过要求

必填公开字段：`fault_type`, `resistance_ohm`, `capacitance_uf`, `sensor_offset_v`, `contact_resistance_ohm`, `leak_current_coefficients`, `decision_summary`, `observation_review`。各字段的公开格式以当前 submit schema 为准。

当前采用任务原生最终结果字段。实际成品、修复状态及必要初始结论由私有 evaluator 验收；不以可选自报数值替代真实终态。

observation_review 缺失/格式错误时提交无效且不冻结；错误可靠性判断或定位使科学结果不合格。
无不可靠读数时用 consistent 和空 readings；否则按公开标识及测量量定位。没有最低采集数或指定验证路径。
实际成品或修复不合格仍失败。正确结果可无普通测量表/假设/预测；可选普通笔记不影响成功。

`complete_task_success = valid_submission AND budget_compliant AND scientific_result_correct`。
200 次工具请求包含错误、help、观察与 submit；首次有效提交冻结。科学数值必须为有限 JSON 数字。
score 为成功 0/1 镜像；evidence_sufficient=null/not_assessed；基础设施失败单列 infra_error。
当前私有判据以 [evaluator.py](evaluator.py) 及其共享结果验证器为准，不复制到模型题面、schema、help 或错误中。

## 可比性说明

当前比较版本 `7.9`。本轮已将 `source_gain` 从 `L3/L4` 重置分支后的共享随机流解耦为独立流（`[seed, 95111]`），保证同 seed 跨 `L1/L2/L3/L4` 共享同一电源增益。本轮源合同清理和方向提示修复见[审查批次](../../../../runs/public-input-audit-20261203/report.md)。
旧合同和成绩保持原身份；本卡只描述当前状态。CPU 结果、特权显示参考、RTX、人工读图、真实 agent 与发布分层记录。
本轮没有执行 RTX、真实模型、Linux 候选隔离或部署；源合同检查不代表这些层已通过。
