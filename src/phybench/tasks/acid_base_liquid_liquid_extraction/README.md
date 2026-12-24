# Target Compound Isolation by Acid-Base Liquid-Liquid Extraction

`acid_base_liquid_liquid_extraction` · 当前版本 `5.9` · 本地开发候选

评测协议 `scientific-result-only-v1`；条件协议 `law-observation-2x2-v1`。本卡含开发者科学设计，不作为模型输入。
注册身份见[当前状态](../../../../docs/current-status.md)，规则见[实验规范](../../../../docs/experiment-spec.md)。

## 类型

preparation。四档、cli/visual 双轨。

## 科学问题

Prepare a pooled organic product containing at least 92% of the initial target A and at least 92% A purity by mass, using at most 30.0 mL fresh organic solvent.

### 实验出处与参考文献

不同 pH 下的萃取实验说明，溶质的电离状态会改变两相分配。任务将这一关系用于两种教学组分的分离和多次萃取后的合并回收。

- **补充论文**　Taouba 等（2025），[Solubility and Extractability in the Pharmaceutical Sciences: A Practical Exercise with Pure Compounds](https://doi.org/10.1021/acs.jchemed.4c00241)，*Journal of Chemical Education*。
- **补充教材或讲义**　[David Harvey，《Analytical Chemistry 2.1》§7.7，Liquid–Liquid Extractions](https://chem.libretexts.org/Bookshelves/Analytical_Chemistry/Analytical_Chemistry_2.1_by_David_Harvey/Analytical_Chemistry_2.1_%28Harvey%29/07%3A_Obtaining_and_Preparing_Samples_for_Analysis/7.07%3A_Liquid-Liquid_Extractions)。

## 仪器与工具

| 工具 | 作用 | 数值轨返回 | 视觉轨返回 |
| --- | --- | --- | --- |
| `help` | Return the public task, controls, ranges, units, and tool contract. | 当前目标、仪器说明、单位、域与提交格式 | 当前目标、仪器说明、单位、域与提交格式 |
| `state_hypothesis` | 可选科学笔记 | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `set_ph` | Set aqueous pH before adding fresh solvent. | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `add_solvent` | Add fresh organic solvent for the current contact. | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `equilibrate` | Mix and settle the current contact; repetition does not add fresh solvent. | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `assay_phase` | Acquire a new calibrated phase mass assay; read the instrument image. | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `separate` | Retain aqueous raffinate and collect the organic layer to the chosen pool. | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `observe` | Reobserve the current apparatus without acquiring a new assay. | 操作回执；采集/读取时提供量化仪表显示 | 操作回执；相应采集/observe 经 RTX 提供图像，不夹带读数真值 |
| `submit` | 提交最终科学结果及必交 observation_review；首次有效提交冻结 | 格式/接收回执，不返回科学验收精度 | 格式/接收回执，不返回科学验收精度 |


当前源合同在 [contract.py](contract.py) 和 [studio.py](studio.py)；最终公共投影在共享 discovery/catalog 入口。
基础科学公式、仪器标定、单位、分度、操作域与真实成品/修复目标可以公开；验收误差公式、数值余量和验证查询选择保持私有。
当前采用任务原生最终结果字段。实际成品、修复状态及必要初始结论由私有 evaluator 验收；不以可选自报数值替代真实终态。

## 视角

公开枚举：`overview`、`ph_meter`、`separatory_funnel`、`fraction_rack`、`assay`。由 `capture_request` / `camera_view`实际分派；readout/instruments等组合别名按采集合同展开到物理相机，不用离线USD相机数冒充实际视角数。

仪器/量/单位与分度见上一章。视觉操作回执不附数字真值；RGB面由相同受扰量化事件驱动。新状态或新样按公开工具产生独立采集；重看原事件固定。图像数量或模型是否消费某图只留基础设施诊断，不控制成功。

## 题面

> Prepare a pooled organic product containing at least 92% of the initial target A and at least 92% A purity by mass, using at most 30.0 mL fresh organic solvent.

四档公共目标与最终结果字段一致。全部任务必交 observation_review；普通测量表、假设、解释与预测仍可选。

## 难度

| 规律/观测二维轴 | 理想状态：正常分度量化 | 真实状态：稀疏局部显示异常 |
| --- | --- | --- |
| 已知基准规律 | L1 | L2 |
| 基准族重估仍失效 | L3 | L4 |

K_A=7–11、K_B=3–5；基础pKa_A=4.8±0.08、pKa_B=7.4±0.08，二者同加样品位移U(−0.8,0.8)。L3/L4第二pKa=U(5.0,5.4)+同一位移。位移不是观测误差；相对分离范围保持一致，仪器pH2–8可覆盖。

L2/L4在第1/2接触、organic/aqueous、第1/2次新分析之一，将A显示乘0.78/1.22；独立流，整局最多一次，原事件固定，新分析恢复。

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

当前比较版本 `5.9`。视觉测定回执提供 `reading_id` 和 `display_quantities`，可用它们将仪表标签对应到观测复核的标识和量名。
旧合同和成绩保持原身份；本卡只描述当前状态。CPU 结果、特权显示参考、RTX、人工读图、真实 agent 与发布分层记录。
本轮没有执行 RTX、真实模型、Linux 候选隔离或部署；源合同检查不代表这些层已通过。
