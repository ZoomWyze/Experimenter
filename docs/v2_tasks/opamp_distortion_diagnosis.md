# Nonlinear Distortion and Fault Diagnosis in Operational Amplifiers（opamp_distortion_diagnosis，V2）

该页描述当前 V2 注册任务的实现入口与公共评测合同。身份以 V2 快照和正式 50 题清单为准。

| 项目 | 当前值 |
| --- | --- |
| 任务类型 | diagnosis |
| 注册版本 | 6.6 |
| V2 求解器 | [OpampDistortionV2Lab](../../src/phybench_v2/tasks/opamp_distortion_diagnosis.py) |
| V2 模块 | [opamp_distortion_diagnosis.py](../../src/phybench_v2/tasks/opamp_distortion_diagnosis.py) |
| 档位 | L1、L2、L3、L4 |
| 轨道 | cli、visual |
| 评测合同 | scientific-result-only-v1 |
| 复核合同 | required-scientific-review-v1 |

## 当前实现边界

运行时入口由 `phybench_v2.labs.open_task_lab` 分派。执行记录须同时标明本页注册版本、V2 内核版本、实际求解器与源码摘要。任务科学机制、公开操作和结果字段以链接的 V2 求解器及其注册合同为准。所有轨道和档位都必须提交 `observation_review`。私有验收精度不得进入题面、工具帮助或错误信息。

## V2 求解器说明

Single-pole closed-loop op-amp with slew/rail limits and optional extra feedback pole.

## V2 公开目标与操作

**目标**：Complete the opamp_distortion_diagnosis experiment using public instrument readings.

**公开操作说明**：Use the listed task operations to acquire evidence and submit the task result. Every final submission must include observation_review.

**V2 工具入口**：`lab_camera_inspect_station`, `lab_camera_inspect_view`, `lab_camera_overview`, `lab_dc_close_switch`, `lab_dc_open_switch`, `lab_dc_service`, `lab_dc_set_load`, `lab_dc_set_source`, `lab_dc_status`, `lab_kernel_status`, `lab_meter_events`, `lab_meter_replay`, `lab_op_calculate`, `lab_op_help`, `lab_op_read_sweep`, `lab_op_replace_unit`, `lab_op_step_excitation`, `lab_station_ports`, `lab_station_use`, `lab_wire_connect`, `lab_wire_disconnect`, `lab_wire_drive`, `lab_wire_status`, `submit`

## 科学目标与依据

以下目标和依据已复制到 V2 自有文档数据，保留作科学来源线索。历史版本的模型和交互合同不定义当前 V2 行为。正式评测前，应以 V2 求解器、当前公开合同和匹配版本的独立证据核实本节内容。

## 科学问题

Determine quantitative original small-signal gain and phase relationships of the amplifier, and restore the actual apparatus to its specified working condition.

### 实验出处与参考文献

论文讨论压摆率引起的运放失真。原实验课程涵盖增益、带宽、压摆率与饱和，任务另外要求定位故障并验证修复。

- **补充论文**　Allen（1977），[Slew induced distortion in operational amplifiers](https://doi.org/10.1109/jssc.1977.1050838)，*IEEE Journal of Solid-State Circuits*。
- **原调研教材或讲义（`52f867b`）**　[MIT 6.101，Lab 4，运算放大器的增益、带宽与失真](https://ocw.mit.edu/courses/6-101-introductory-analog-electronics-laboratory-spring-2007/resources/lab4/)。

## 迁移状态

本页包含早期任务材料迁入的科学目标摘要和 V2 当前实现入口。运行只依赖 `phybench_v2` 注册表、求解器及内核；早期任务包不会作为 V2 的运行依赖。
