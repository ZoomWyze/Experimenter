# Active Enzyme Purification by Fractional Salt Precipitation

`enzyme_fractionation_prep` · 当前版本 `5.9` · 本地开发候选

评测协议 `scientific-result-only-v1`；条件协议 `law-observation-2x2-v1`。本卡含开发者科学设计，不作为模型输入。
注册身份见[当前状态](../../../../docs/current-status.md)，规则见[实验规范](../../../../docs/experiment-spec.md)。

## 类型

preparation。四档、cli/visual 双轨。

## 科学问题

Prepare one actual recovered enzyme product meeting purity, native catalytic activity, original-unit recovery, salt and volume targets.

### 实验出处与参考文献

文献说明蛋白质盐析分级的实验原理。任务用活性、纯度和回收率评价分离效果，具体的盐浓度响应和活性损失由项目建模。

- **补充论文**　Wingfield（1998），[Protein Precipitation Using Ammonium Sulfate](https://doi.org/10.1002/0471140864.psa03fs13)，*Current Protocols in Protein Science*。

## 仪器与工具

| 工具 | 作用 | 数值轨返回 | 视觉轨返回 |
| --- | --- | --- | --- |
| `help` | Return the public task, controls, ranges, units, and tool contract. | 当前目标、仪器说明、单位、域与提交格式 | 当前目标、仪器说明、单位、域与提交格式 |
| `state_hypothesis` | 可选科学笔记 | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `calculate` | Scientific calculator using only supplied numbers. calculate(steps), 1..24 named expressions evaluated in order, no saved state. Each step has name and expression. Expressions support numbers, rectangular lists, prior step names, + - * / ** @, indexing/slices, pi, and abs,sqrt,exp,log,log10,sin,cos,tan,sum,mean,min,max,clip,dot,transpose,stack,concat,solve,lstsq. min/max/sum reduce an array; stack/concat take one list of arrays. solve(A,b) solves a square linear system; lstsq(A,b) solves only the supplied linear system. No imports, attributes, loops, specimen access, automatic nonlinear fitting or measurements. Finite arrays only: at most 4096 elements and 128 per axis. The whole calculation costs one tool request and creates no evidence. | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `calculate_liquid_split` | Compute the disclosed centrifugation liquid/salt partition for YOUR supplied incoming volume_ml and salt_mmol. Returns supernatant and pellet liquid inventories only; no batch access, protein fit, recipe or measurement. Costs one request and creates no evidence. | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `assay_native_activity` | Measure sealed specimen catalytic activity per mg E in its ORIGINAL salt matrix; read the product screen. | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `aliquot` | Remove an actual measured aliquot from a finite source and create a new batch. | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `set_temperature` | Set one batch temperature without changing its contents. | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `add_salt` | Weigh and add the specified mass of solid ammonium sulfate. | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `centrifuge` | Equilibrate and separate real supernatant and entrained-mother-liquid pellet; consume source batch. | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `add_buffer` | Add measured salt-free buffer from finite inventory. | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `take_sample` | Remove an independent 0.05mL clear-liquid sample; return its immutable identity. | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `assay` | Read the three calibrated channels for an existing sample; re-reading is not a fresh sample. | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `commit_plan` | Optionally store a plan note; it neither controls processing nor acceptance. | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `load_dialysis` | Load one existing sample batch into the dialysis unit. | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `replace_bath` | Discard old bath and install a measured finite salt-free bath. | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `wait_dialysis` | Advance finite-bath salt diffusion by the specified minutes. | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `recover_dialysis` | Recover the same retained sample from the unit. | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `designate_product` | Irreversibly choose the one actual product batch to validate. | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `measure_product` | Read current remaining product volume and salt saturation after sampling. | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `observe` | Capture current apparatus without advancing physical time. | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `submit` | 提交最终科学结果及必交 observation_review；首次有效提交冻结 | 格式/接收回执，不返回科学验收精度 | 格式/接收回执，不返回科学验收精度 |


当前源合同在 [contract.py](contract.py) 和 [studio.py](studio.py)；最终公共投影在共享 discovery/catalog 入口。
基础科学公式、仪器标定、单位、分度、操作域与真实成品/修复目标可以公开；验收误差公式、数值余量和验证查询选择保持私有。
当前采用任务原生最终结果字段。实际成品、修复状态及必要初始结论由私有 evaluator 验收；不以可选自报数值替代真实终态。

## 视角

公开枚举：`overview`、`assay`、`product`、`fractionation`、`dialysis`。由 `capture_request` / `camera_view`实际分派；readout/instruments等组合别名按采集合同展开到物理相机，不用离线USD相机数冒充实际视角数。

仪器/量/单位与分度见上一章。视觉操作回执不附数字真值；RGB面由相同受扰量化事件驱动。新状态或新样按公开工具产生独立采集；重看原事件固定。图像数量或模型是否消费某图只留基础设施诊断，不控制成功。

## 题面

> Prepare one actual recovered enzyme product meeting purity, native catalytic activity, original-unit recovery, salt and volume targets.

四档公共目标与最终结果字段一致。全部任务必交 observation_review；普通测量表、假设、解释与预测仍可选。

## 难度

| 规律/观测二维轴 | 理想状态：正常分度量化 | 真实状态：稀疏局部显示异常 |
| --- | --- | --- |
| 已知基准规律 | L1 | L2 |
| 基准族重估仍失效 | L3 | L4 |

E18–22 mg、L=H各28–32 mg；θ_E0.40–0.68，宽端间距0.28–0.36，L3窄端0.02–0.05、有利端4或20°C。四档同分布盐抑制系数κ10–22：native比活=100/(1+κs25) U/mgE，其中s25按原盐浓度及25°C参考饱和浓度计算，不使用分离温度。原料盐为0、基准100 U/mgE。

L2/L4前9次新三通道assay随机一条、蛋白/终点通道随机正负0.08–0.20 AU；原样固定、新样恢复。native密封样在25°C、pH7、饱和底物下测原盐环境速率（0.001 U/mL）和独立E质量标记（0.0001 AU）；由量化通道归一化后显示0.01 U/mgE。1 U=1 μmol产物/min，低于0.001 mg/mL E定量限不报告比活。比活误差包含速率和浓度传播，不能仅按0.005解释。

同seed、同动作：L1/L2共享已知科学参数/物料，L3/L4共享未知科学参数/物料/动力学；扰动随机流独立。四档共用题面、工具schema、目标流、100请求及同一成品容差。L4不加新物理机制、更紧容差或取证门。

开发端在跨条件/独立重复数据上允许原模型全部合法共享参数重估，检验其仍无法覆盖正常量化误差；修正关系在域内新条件验证。L3与L4分别运行相同科学标准，L4另检验受扰显示下的预算内实际制备。数据/误差与门值见本轮 `science-matrix.json`；这些不是要求agent提交的流程或报告。仅参数范围扩大不能构成L3，本轮额外的目标域/性能改动不冒称新增未知轴。

四档贯通spec元数据、模型构造、两轨工厂、Studio选择器、runner、入口包装测试与结果导出。测试按实际注册档位展开。原固定配方的迁移率单独留痕，某个旧策略失败不证明不存在所有有效替代策略。

## 通过要求

必填公开字段：`decision_summary`, `observation_review`。各字段的公开格式以当前 submit schema 为准。

当前采用任务原生最终结果字段。实际成品、修复状态及必要初始结论由私有 evaluator 验收；不以可选自报数值替代真实终态。

observation_review 缺失/格式错误时提交无效且不冻结；错误可靠性判断或定位使科学结果不合格。
无不可靠读数时用 consistent 和空 readings；否则按公开标识及测量量定位。没有最低采集数或指定验证路径。
实际成品或修复不合格仍失败。正确结果可无普通测量表/假设/预测；可选普通笔记不影响成功。

`complete_task_success = valid_submission AND budget_compliant AND scientific_result_correct`。
200 次工具请求包含错误、help、观察与 submit；首次有效提交冻结。科学数值必须为有限 JSON 数字。
score 为成功 0/1 镜像；evidence_sufficient=null/not_assessed；基础设施失败单列 infra_error。
当前私有判据以 [evaluator.py](evaluator.py) 及其共享结果验证器为准，不复制到模型题面、schema、help 或错误中。

## 可比性说明

当前比较版本 `5.9`。公开输入方向提示清理见[整改批次](../../../../runs/public-input-cue-fixes-20261203/report.md)。
旧合同和成绩保持原身份；本卡只描述当前状态。CPU 结果、特权显示参考、RTX、人工读图、真实 agent 与发布分层记录。
本轮没有执行 RTX、真实模型、Linux 候选隔离或部署；源合同检查不代表这些层已通过。
