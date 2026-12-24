# Acetate Buffer Preparation at a Target pH（buffer_prep，V2）

该页描述当前 V2 注册任务的实现入口与公共评测合同。身份以 V2 快照和正式 50 题清单为准。

| 项目 | 当前值 |
| --- | --- |
| 任务类型 | preparation |
| 注册版本 | 7.10 |
| V2 求解器 | [BufferPrepV2Lab](../../src/phybench_v2/tasks/buffer_prep.py) |
| V2 模块 | [buffer_prep.py](../../src/phybench_v2/tasks/buffer_prep.py) |
| 档位 | L1、L2、L3、L4 |
| 轨道 | cli、visual |
| 评测合同 | scientific-result-only-v1 |
| 复核合同 | required-scientific-review-v1 |

## 当前实现边界

运行时入口由 `phybench_v2.labs.open_task_lab` 分派。执行记录须同时标明本页注册版本、V2 内核版本、实际求解器与源码摘要。任务科学机制、公开操作和结果字段以链接的 V2 求解器及其注册合同为准。所有轨道和档位都必须提交 `observation_review`。私有验收精度不得进入题面、工具帮助或错误信息。

## V2 求解器说明

Acetate + unlabelled second weak acid buffer preparation (ideal dilute approx; product acceptance only).

## V2 公开目标与操作

**目标**：Deliver the mixed buffer at the indicated pH and capacity. Submit beaker_id.

**公开操作说明**：Prepare a fresh beaker with stock and water. Use the listed dispensing and measurement operations on the current beaker.

**V2 工具入口**：`lab_camera_inspect_station`, `lab_camera_inspect_view`, `lab_camera_overview`, `lab_kernel_status`, `lab_material_balance`, `lab_material_create_stock`, `lab_material_transfer`, `lab_meter_events`, `lab_meter_replay`, `lab_op_calculate`, `lab_op_dispense_diluent`, `lab_op_dispense_reagent`, `lab_op_equilibrate`, `lab_op_help`, `lab_op_prepare_vessel`, `lab_op_public_setup`, `lab_op_read_storage_capacity`, `lab_slot_consume`, `lab_slot_status`, `lab_spectral_blank`, `lab_spectral_measure`, `lab_station_ports`, `lab_station_use`, `lab_wire_connect`, `lab_wire_disconnect`, `lab_wire_drive`, `lab_wire_status`, `submit`

## 科学目标与依据

以下目标和依据已复制到 V2 自有文档数据，保留作科学来源线索。历史版本的模型和交互合同不定义当前 V2 行为。正式评测前，应以 V2 求解器、当前公开合同和匹配版本的独立证据核实本节内容。

## 科学问题

Prepare an actual acetate-containing buffer meeting both the displayed target pH and differential buffer capacity. Submit the identifier of the retained finished beaker.

### 实验出处与参考文献

论文以乙酸和乙酸钠体系演示缓冲容量，说明相近的 pH 可以对应不同的缓冲能力。任务分别检验成品 pH 与微分缓冲容量。

- **补充论文**　Donahue & Panek（1985），[Buffer capacity of various acetic acid-sodium acetate systems: A lecture experiment](https://doi.org/10.1021/ed062p337)，*Journal of Chemical Education*。

## 迁移状态

本页包含早期任务材料迁入的科学目标摘要和 V2 当前实现入口。运行只依赖 `phybench_v2` 注册表、求解器及内核；早期任务包不会作为 V2 的运行依赖。
