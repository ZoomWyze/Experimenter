# RC Circuit Fault Diagnosis and Repair Validation（rc_circuit_fault，V2）

该页描述当前 V2 注册任务的实现入口与公共评测合同。身份以 V2 快照和正式 50 题清单为准。

| 项目 | 当前值 |
| --- | --- |
| 任务类型 | diagnosis |
| 注册版本 | 7.9 |
| V2 求解器 | [RCDiagnosisV2Lab](../../src/phybench_v2/tasks/rc_diagnosis_v2.py) |
| V2 模块 | [rc_diagnosis_v2.py](../../src/phybench_v2/tasks/rc_diagnosis_v2.py) |
| 档位 | L1、L2、L3、L4 |
| 轨道 | cli、visual |
| 评测合同 | scientific-result-only-v1 |
| 复核合同 | required-scientific-review-v1 |

## 当前实现边界

运行时入口由 `phybench_v2.labs.open_task_lab` 分派。执行记录须同时标明本页注册版本、V2 内核版本、实际求解器与源码摘要。任务科学机制、公开操作和结果字段以链接的 V2 求解器及其注册合同为准。所有轨道和档位都必须提交 `observation_review`。私有验收精度不得进入题面、工具帮助或错误信息。

## V2 求解器说明

Full diagnosis/repair bench with decoupled `source_gain` and validation interlock.

## V2 公开目标与操作

**目标**：Identify the original fault and restore healthy operation before submitting.

**公开操作说明**：Reset before service or isolated resistance measurement. At most two distinct parts. Validation locks repair. Submit initial_fault and observation_review.

**V2 工具入口**：`lab_camera_inspect_station`, `lab_camera_inspect_view`, `lab_camera_overview`, `lab_dc_close_switch`, `lab_dc_open_switch`, `lab_dc_service`, `lab_dc_set_load`, `lab_dc_set_source`, `lab_dc_status`, `lab_kernel_status`, `lab_meter_events`, `lab_meter_replay`, `lab_op_calculate`, `lab_op_discharge_storage`, `lab_op_help`, `lab_op_read_isolated_ohmmeter`, `lab_op_replace_element`, `lab_op_select_branch`, `lab_op_set_source`, `lab_op_start_validation`, `lab_op_wait_and_read`, `lab_station_ports`, `lab_station_use`, `lab_wire_connect`, `lab_wire_disconnect`, `lab_wire_drive`, `lab_wire_status`, `submit`

## 科学目标与依据

以下目标和依据已复制到 V2 自有文档数据，保留作科学来源线索。历史版本的模型和交互合同不定义当前 V2 行为。正式评测前，应以 V2 求解器、当前公开合同和匹配版本的独立证据核实本节内容。

## 科学问题

Diagnose the original RC circuit, quantify capacitance, leakage current and parasitic measurement or connector effects, and restore the actual circuit to its healthy operating state.

### 实验出处与参考文献

两篇论文分别讨论电容放电时间与绝缘漏电。任务将电容、漏电和测量支路置于同一诊断环境，未假定某种具体材料缺陷。

- **补充论文**　Cleveland & Hirschi（1979），[Discharge time for a capacitor](https://doi.org/10.1119/1.11927)，*American Journal of Physics*。
- **补充论文**　Teverovsky（2014），[Insulation Resistance and Leakage Currents in Low-Voltage Ceramic Capacitors With Cracks](https://doi.org/10.1109/tcpmt.2014.2318178)，*IEEE Transactions on Components, Packaging and Manufacturing Technology*。

## 迁移状态

本页包含早期任务材料迁入的科学目标摘要和 V2 当前实现入口。运行只依赖 `phybench_v2` 注册表、求解器及内核；早期任务包不会作为 V2 的运行依赖。
