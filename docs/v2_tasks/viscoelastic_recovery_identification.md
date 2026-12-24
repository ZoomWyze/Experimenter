# Viscoelastic Constitutive Identification from Creep and Recovery（viscoelastic_recovery_identification，V2）

该页描述当前 V2 注册任务的实现入口与公共评测合同。身份以 V2 快照和正式 50 题清单为准。

| 项目 | 当前值 |
| --- | --- |
| 任务类型 | identification |
| 注册版本 | 5.7 |
| V2 求解器 | [ViscoelasticRecoveryV2Lab](../../src/phybench_v2/tasks/viscoelastic_recovery_identification.py) |
| V2 模块 | [viscoelastic_recovery_identification.py](../../src/phybench_v2/tasks/viscoelastic_recovery_identification.py) |
| 档位 | L1、L2、L3、L4 |
| 轨道 | cli、visual |
| 评测合同 | scientific-result-only-v1 |
| 复核合同 | required-scientific-review-v1 |

## 当前实现边界

运行时入口由 `phybench_v2.labs.open_task_lab` 分派。执行记录须同时标明本页注册版本、V2 内核版本、实际求解器与源码摘要。任务科学机制、公开操作和结果字段以链接的 V2 求解器及其注册合同为准。所有轨道和档位都必须提交 `observation_review`。私有验收精度不得进入题面、工具帮助或错误信息。

## V2 求解器说明

Linear viscoelastic creep/recovery (single recovery vs slow recovery / terminal flow).

## V2 公开目标与操作

**目标**：Complete the viscoelastic_recovery_identification experiment using public instrument readings.

**公开操作说明**：Use the listed task operations to acquire evidence and submit the task result. Every final submission must include observation_review.

**V2 工具入口**：`lab_camera_inspect_station`, `lab_camera_inspect_view`, `lab_camera_overview`, `lab_kernel_status`, `lab_meter_events`, `lab_meter_replay`, `lab_op_apply_load_step`, `lab_op_calculate`, `lab_op_help`, `lab_slot_consume`, `lab_slot_status`, `lab_station_ports`, `lab_station_use`, `lab_wire_connect`, `lab_wire_disconnect`, `lab_wire_drive`, `lab_wire_status`, `submit`

## 科学目标与依据

以下目标和依据已复制到 V2 自有文档数据，保留作科学来源线索。历史版本的模型和交互合同不定义当前 V2 行为。正式评测前，应以 V2 求解器、当前公开合同和匹配版本的独立证据核实本节内容。

## 科学问题

Determine the quantitative mechanical displacement relationship of the supplied specimen under the available load histories.

### 实验出处与参考文献

论文研究蠕变模型的正反问题。任务通过加载、卸载与恢复历程辨识多个延迟响应，载荷历史叠加的原教学依据见下列讲义。

- **补充论文**　Itou 等（2024），[Forward and inverse problems for creep models in viscoelasticity](https://doi.org/10.1098/rsta.2023.0295)，*Philosophical Transactions of the Royal Society A: Mathematical, Physical and Engineering Sciences*。
- **原调研教材或讲义（`e3a3c62`）**　[MIT，David Roylance，《Engineering Viscoelasticity》（2001），第 4 节及习题 8–11](https://web.mit.edu/course/3/3.11/www/modules/visco.pdf)。

## 迁移状态

本页包含早期任务材料迁入的科学目标摘要和 V2 当前实现入口。运行只依赖 `phybench_v2` 注册表、求解器及内核；早期任务包不会作为 V2 的运行依赖。
