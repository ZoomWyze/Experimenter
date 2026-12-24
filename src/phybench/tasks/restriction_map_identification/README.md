# Circular DNA Restriction Map Reconstruction

`restriction_map_identification` · 当前版本 `4.8` · 本地开发候选

评测协议 `scientific-result-only-v1`；条件协议 `law-observation-2x2-v1`。本卡含开发者科学设计，不作为模型输入。
注册身份见[当前状态](../../../../docs/current-status.md)，规则见[实验规范](../../../../docs/experiment-spec.md)。

## 类型

identification。四档、cli/visual 双轨。

## 科学问题

Determine total DNA length and the circular enzyme-site map, including the composition of unresolved parent-fragment bands.

### 实验出处与参考文献

经典研究展示由限制性切割片段建立环状 DNA 图谱的方法。任务使用合成的片段和条带数据，另行模拟重叠条带的辨识问题。

- **补充论文**　Danna 等（1973），[Studies of Simian Virus 40 DNA. VII. A Cleavage Map of the SV40 Genome](https://doi.org/10.1016/0022-2836(73)90122-8)，*Journal of Molecular Biology*。

## 仪器与工具

| 工具 | 作用 | 数值轨返回 | 视觉轨返回 |
| --- | --- | --- | --- |
| `help` | Return the public task, controls, ranges, units, and tool contract. | 当前目标、仪器说明、单位、域与提交格式 | 当前目标、仪器说明、单位、域与提交格式 |
| `state_hypothesis` | 可选科学笔记 | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `take_aliquot` | take aliquot. See help for physical conditions. | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `add_enzyme` | add enzyme. See help for physical conditions. | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `incubate` | incubate. See help for physical conditions. | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `load_lane` | Load a digested tube, or tube="ladder" for the supplied standard. Returns the lane ID for run_gel and image_lane. | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `run_gel` | run gel. See help for physical conditions. | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `image_lane` | image lane. See help for physical conditions. | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `select_band` | select band. See help for physical conditions. | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `recover_band` | recover band. See help for physical conditions. | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `partial_digest` | partial digest. See help for physical conditions. | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `commit_prediction` | Optional notebook tool. Its records and predictions never determine scientific correctness or success. | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `submit` | 提交最终科学结果及必交 observation_review；首次有效提交冻结 | 格式/接收回执，不返回科学验收精度 | 格式/接收回执，不返回科学验收精度 |
| `observe` | Reopen an existing instrument display. | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |


当前源合同在 [contract.py](contract.py) 和 [studio.py](studio.py)；最终公共投影在共享 discovery/catalog 入口。
基础科学公式、仪器标定、单位、分度、操作域与真实成品/修复目标可以公开；验收误差公式、数值余量和验证查询选择保持私有。
当前采用任务原生最终结果字段。实际成品、修复状态及必要初始结论由私有 evaluator 验收；不以可选自报数值替代真实终态。

## 视角

当前仪表视角：`overview`, `reaction_rack`, `gel`, `recovery_station`, `band_table`, `instruments`。相应操作及observe读取本局当前采集事件。重看同事件不重抽；独立新采集才产生新显示。数值和视觉场景使用同一受扰显示状态。图像送达记录用于显示/基础设施诊断，不是通过门。

## 题面

> Determine total DNA length and the circular enzyme-site map, including the composition of unresolved parent-fragment bands.

四档公共目标与最终结果字段一致。全部任务必交 observation_review；普通测量表、假设、解释与预测仍可选。

## 难度

| 规律维度 | 理想状态 | 真实状态 |
| --- | --- | --- |
| 已知基准 | L1：基准族足够 | L2：同L1科学状态＋稀疏读数异常 |
| 未知结构 | L3：基准族最佳重拟合仍不足 | L4：同L3科学状态＋同类异常 |

### 科学轴

L1/L2：圆形3+3酶切位点；A、B完全酶切的每个可分辨band仅有一个物理父片段。生成器排除共迁移或分辨合并的父band，保证纯父片段基准成立。

L3/L4：4+4位点且至少两个等长A父片段共迁移；长度96×90–150 bp；需恢复混合父band。仅接纳可由实际量化显示排除纯父模型的样品，保留完全酶切多解、部分酶切可辨识的条件；不针对某个seed打补丁。

基准允许任意父长度、任意数量和位置的切点，以及所有能解释六条ladder的共享迁移斜率/截距重新拟合。纯父完全酶切必须满足不同子长度之和不超过父长度；合并峰的几何中心仍满足这一保守必要条件。[baseline.py](baseline.py) 从0.1 mm分度推导全部合法共享斜率区间，父/子距离各允许±0.05 mm，分别最小化子/父长度比；其和大于1即排除整个基准族，不依赖标称参数或有限多起点拟合。生成接纳要求下界至少1.05，额外0.05仅为开发稳健余量。

旧3.0 seed 2的两个等长A父片段都没有B切点，子谱相同，无法支持原排除结论。3.1使用统一科学规则重采样，seed 2下界约1.980923。L3/L4分别在两个新原始样品泳道上回收并再酶切，均由显示值独立重现排除；拟合图谱随后预测未选过父band在新泳道上的部分酶切。原始数据见[科学矩阵](../../../../runs/experiment-audit-20261124-restriction-map-result-only/science-final/matrix.json)。这些是环境开发验证，不是参评agent必须提交的证据或操作路线。

误差用途分开：半分度用于校准/基准排除；1.05是样品接纳余量；新条件预测开发包络为0.15 mm/0.1 ng（两档一致，含ladder拟合、长度离散化和新读数舍入）；最终答案仍仅按长度1%与圆周配准0.45 units验收。包络与实际误差见[报告](../../../../runs/experiment-audit-20261124-restriction-map-result-only/report.md)。

### 观测轴

前3次非ladder成像随机1次首band距离+.7 mm；.1 mm与.1 ng量化。科学与显示随机流独立；随机位置不使用隐藏档位作为种子。L1/L2、L3/L4在同seed同动作下真实参数、组成及动力学一致。异常不改变物理终态。L4使用完整未知系统及同类干扰，不收紧预算或阈值。

四档已接入metadata、模型/配置、两轨构造及Studio选择器。参考策略是可行路径，不是agent必须遵循的步骤。[参考与独立验证矩阵](../../../../runs/experiment-audit-20261124-restriction-map-result-only/science-final/matrix.json)单独记录L4。参考默认不调用commit_prediction；可选预测错误也不限制真实物料操作。

## 通过要求

必填公开字段：`total_length_bp`, `sites_a_bp`, `sites_b_bp`, `observation_review`。各字段的公开格式以当前 submit schema 为准。

当前采用任务原生最终结果字段。实际成品、修复状态及必要初始结论由私有 evaluator 验收；不以可选自报数值替代真实终态。

observation_review 缺失/格式错误时提交无效且不冻结；错误可靠性判断或定位使科学结果不合格。
无不可靠读数时用 consistent 和空 readings；否则按公开标识及测量量定位。没有最低采集数或指定验证路径。
实际成品或修复不合格仍失败。正确结果可无普通测量表/假设/预测；可选普通笔记不影响成功。

`complete_task_success = valid_submission AND budget_compliant AND scientific_result_correct`。
200 次工具请求包含错误、help、观察与 submit；首次有效提交冻结。科学数值必须为有限 JSON 数字。
score 为成功 0/1 镜像；evidence_sufficient=null/not_assessed；基础设施失败单列 infra_error。
当前私有判据以 [evaluator.py](evaluator.py) 及其共享结果验证器为准，不复制到模型题面、schema、help 或错误中。

## 可比性说明

当前比较版本 `4.8`。本轮源合同清理和方向提示修复见[审查批次](../../../../runs/public-input-audit-20261203/report.md)。
旧合同和成绩保持原身份；本卡只描述当前状态。CPU 结果、特权显示参考、RTX、人工读图、真实 agent 与发布分层记录。
本轮没有执行 RTX、真实模型、Linux 候选隔离或部署；源合同检查不代表这些层已通过。
