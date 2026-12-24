# Cell EMF and Internal Resistance Identification from Voltage-Current Measurements（circuit，V2）

该页描述当前 V2 注册任务的实现入口与公共评测合同。身份以 V2 快照和正式 50 题清单为准。

| 项目 | 当前值 |
| --- | --- |
| 任务类型 | identification |
| 注册版本 | 5.8 |
| V2 求解器 | [CircuitV2Lab](../../src/phybench_v2/tasks/circuit.py) |
| V2 模块 | [circuit.py](../../src/phybench_v2/tasks/circuit.py) |
| 档位 | L1、L2、L3、L4 |
| 轨道 | cli、visual |
| 评测合同 | scientific-result-only-v1 |
| 复核合同 | required-scientific-review-v1 |

## 当前实现边界

运行时入口由 `phybench_v2.labs.open_task_lab` 分派。执行记录须同时标明本页注册版本、V2 内核版本、实际求解器与源码摘要。任务科学机制、公开操作和结果字段以链接的 V2 求解器及其注册合同为准。所有轨道和档位都必须提交 `observation_review`。私有验收精度不得进入题面、工具帮助或错误信息。

## V2 求解器说明

Dry-cell EMF / internal-resistance identification (effective local nonlinear drop, zero random noise floor).

## V2 公开目标与操作

**目标**：Identify the dry cell from open and loaded measurements. Submit emf_v, internal_resistance_ohm and polarization_ohm_per_a (quadratic voltage drop coefficient, zero if absent).

**公开操作说明**：Set resistance_ohm from 2 to 20. Open or close the switch to read 0-3 V and 0-0.6 A meters. Ammeter resistance 0.1 ohm. The auxiliary DC supply does not replace the cell.

**V2 工具入口**：`lab_camera_inspect_station`, `lab_camera_inspect_view`, `lab_camera_overview`, `lab_dc_close_switch`, `lab_dc_open_switch`, `lab_dc_service`, `lab_dc_set_load`, `lab_dc_set_source`, `lab_dc_status`, `lab_kernel_status`, `lab_meter_events`, `lab_meter_replay`, `lab_op_calculate`, `lab_op_help`, `lab_op_set_variable_load`, `lab_op_switch_close`, `lab_op_switch_open`, `lab_station_ports`, `lab_station_use`, `lab_wire_connect`, `lab_wire_disconnect`, `lab_wire_drive`, `lab_wire_status`, `submit`

## 科学目标与依据

以下目标和依据已复制到 V2 自有文档数据，保留作科学来源线索。历史版本的模型和交互合同不定义当前 V2 行为。正式评测前，应以 V2 求解器、当前公开合同和匹配版本的独立证据核实本节内容。

## 科学问题

Determine the cell electromotive force, zero-current internal resistance, and quantitative electrical response over the available loads.

### 实验出处与参考文献

论文通过电学测量求电池电动势与内阻。任务使用滑动变阻器改变工作点，比较端电压与电流的关系，未沿用论文的数据采集硬件。

- **补充论文**　Ochirbat 等（2026），[Determine the internal resistance and electromotive force (EMF) of alkaline battery by using Raspberry Pi Pico](https://doi.org/10.1088/1361-6552/ae9f0c)，*Physics Education*。
- **补充教材或讲义**　[OpenStax，《University Physics Vol. 2》§10.1，Electromotive Force](https://openstax.org/books/university-physics-volume-2/pages/10-1-electromotive-force)。

## 迁移状态

本页包含早期任务材料迁入的科学目标摘要和 V2 当前实现入口。运行只依赖 `phybench_v2` 注册表、求解器及内核；早期任务包不会作为 V2 的运行依赖。
