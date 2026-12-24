# Optical Correlation Identification（bell_correlation_identification，V2）

该页描述当前 V2 注册任务的实现入口与公共评测合同。身份以 V2 快照和正式 50 题清单为准。

| 项目 | 当前值 |
| --- | --- |
| 任务类型 | identification |
| 注册版本 | 1.11 |
| V2 求解器 | [BellCorrelationV2Lab](../../src/phybench_v2/tasks/bell_correlation_identification.py) |
| V2 模块 | [bell_correlation_identification.py](../../src/phybench_v2/tasks/bell_correlation_identification.py) |
| 档位 | L1、L2、L3、L4 |
| 轨道 | cli、visual |
| 评测合同 | scientific-result-only-v1 |
| 复核合同 | required-scientific-review-v1 |

## 当前实现边界

运行时入口由 `phybench_v2.labs.open_task_lab` 分派。执行记录须同时标明本页注册版本、V2 内核版本、实际求解器与源码摘要。任务科学机制、公开操作和结果字段以链接的 V2 求解器及其注册合同为准。所有轨道和档位都必须提交 `observation_review`。私有验收精度不得进入题面、工具帮助或错误信息。

## V2 求解器说明

Phase-controlled photon-pair correlation with optional unresolved spectral doublet (L3/L4).

## V2 公开目标与操作

**目标**：Complete the bell_correlation_identification experiment using public instrument readings.

**公开操作说明**：Use the listed task operations to acquire evidence and submit the task result. Every final submission must include observation_review.

**V2 工具入口**：`lab_camera_inspect_station`, `lab_camera_inspect_view`, `lab_camera_overview`, `lab_kernel_status`, `lab_meter_events`, `lab_meter_replay`, `lab_op_acquire`, `lab_op_calculate`, `lab_op_help`, `lab_spectral_blank`, `lab_spectral_measure`, `lab_station_ports`, `lab_station_use`, `lab_wire_connect`, `lab_wire_disconnect`, `lab_wire_drive`, `lab_wire_status`, `submit`

## 科学目标与依据

以下目标和依据已复制到 V2 自有文档数据，保留作科学来源线索。历史版本的模型和交互合同不定义当前 V2 行为。正式评测前，应以 V2 求解器、当前公开合同和匹配版本的独立证据核实本节内容。

## 科学问题

1.7目标为E(alpha_deg,beta_deg,phase_deg,retardance_deg)，增加Bob侧固定45度快轴补偿器的独立相位命令。两个光学控制在未分辨光谱下耦合，不能用单个相位切片覆盖全域。公共目标不展开E或CHSH计算步骤；CHSH固定在两个相位命令均为0。

非最大纠缠偏振态与白噪声混合，由Born规则生成非负四通道概率。第二臂存在未知旋转；源的参考相位未知。新增可调相位延迟器，phase_deg=0..360为参考波长的命令相位。L1单光谱分量；L3两个未分辨波长分量在同一延迟器获得不同实际相位，其探测概率按权重平均。四个线偏振基只恢复一个相位切片，不能代替跨相位响应辨识。

光谱平均按混合态Born概率与延迟器波长依赖构建。当前双光谱数值分布是可实现态族的教学代理，不声称实测器件拟合、完整光谱层析或无漏洞Bell检验。CHSH目标限定在phase_deg=retardance_deg=0，优化两臂线偏振角。

### 实验出处与参考文献

第一篇给出可调自发参量下转换（SPDC）偏振纠缠光源与双臂关联测量的教学实现，第二篇给出 CHSH 检验的理论依据。双光谱混合及仪器偏置由项目设定。

- **原卡已引论文**　Dehlinger & Mitchell（2002），[Entangled photons, nonlocality, and Bell inequalities in the undergraduate laboratory](https://doi.org/10.1119/1.1498860)，*American Journal of Physics*。[原卡引用的开放预印本](https://arxiv.org/abs/quant-ph/0205171)。
- **补充论文**　Clauser 等（1969），[Proposed Experiment to Test Local Hidden-Variable Theories](https://doi.org/10.1103/physrevlett.23.880)，*Physical Review Letters*。

## 迁移状态

本页包含早期任务材料迁入的科学目标摘要和 V2 当前实现入口。运行只依赖 `phybench_v2` 注册表、求解器及内核；早期任务包不会作为 V2 的运行依赖。
