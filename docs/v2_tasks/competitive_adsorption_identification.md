# Competitive Adsorption and Mass Transfer Identification in Packed Beds（competitive_adsorption_identification，V2）

该页描述当前 V2 注册任务的实现入口与公共评测合同。身份以 V2 快照和正式 50 题清单为准。

| 项目 | 当前值 |
| --- | --- |
| 任务类型 | identification |
| 注册版本 | 5.9 |
| V2 求解器 | [CompetitiveAdsorptionV2Lab](../../src/phybench_v2/tasks/competitive_adsorption_identification.py) |
| V2 模块 | [competitive_adsorption_identification.py](../../src/phybench_v2/tasks/competitive_adsorption_identification.py) |
| 档位 | L1、L2、L3、L4 |
| 轨道 | cli、visual |
| 评测合同 | scientific-result-only-v1 |
| 复核合同 | required-scientific-review-v1 |

## 当前实现边界

运行时入口由 `phybench_v2.labs.open_task_lab` 分派。执行记录须同时标明本页注册版本、V2 内核版本、实际求解器与源码摘要。任务科学机制、公开操作和结果字段以链接的 V2 求解器及其注册合同为准。所有轨道和档位都必须提交 `observation_review`。私有验收精度不得进入题面、工具帮助或错误信息。

## V2 求解器说明

Competitive Langmuir/LDF packed-bed breakthrough (single vs dual domain L3/L4).

## V2 公开目标与操作

**目标**：Complete the competitive_adsorption_identification experiment using public instrument readings.

**公开操作说明**：Use the listed task operations to acquire evidence and submit the task result. Every final submission must include observation_review.

**V2 工具入口**：`lab_camera_inspect_station`, `lab_camera_inspect_view`, `lab_camera_overview`, `lab_kernel_status`, `lab_material_balance`, `lab_material_create_stock`, `lab_material_transfer`, `lab_meter_events`, `lab_meter_replay`, `lab_op_calculate`, `lab_op_help`, `lab_op_run_flow_capture`, `lab_slot_consume`, `lab_slot_status`, `lab_spectral_blank`, `lab_spectral_measure`, `lab_station_ports`, `lab_station_use`, `lab_wire_connect`, `lab_wire_disconnect`, `lab_wire_drive`, `lab_wire_status`, `submit`

## 科学目标与依据

以下目标和依据已复制到 V2 自有文档数据，保留作科学来源线索。历史版本的模型和交互合同不定义当前 V2 行为。正式评测前，应以 V2 求解器、当前公开合同和匹配版本的独立证据核实本节内容。

## 科学问题

Determine the quantitative effluent concentration relationships of the supplied adsorbent cartridge under the available operating histories.

### 实验出处与参考文献

第一篇研究二元体系的固定床穿透曲线，第二篇给出单组分表面吸附的经典基础。多组分竞争与柱内传质在任务中分别建模。

- **补充论文**　Lu 等（2014），[Binary adsorption breakthrough curves in fixed bed: Experiment and prediction](https://doi.org/10.1016/j.jtice.2013.10.018)，*Journal of the Taiwan Institute of Chemical Engineers*。
- **补充论文**　Langmuir（1918），[The Adsorption of Gases on Plane Surfaces of Glass, Mica and Platinum](https://doi.org/10.1021/ja02242a004)，*Journal of the American Chemical Society*。
- **原调研教材或讲义（`e3a3c62`）**　[University of Colorado Boulder，LearnChemE，二元 Langmuir 等温线教学模拟](https://learncheme.com/quiz-yourself/interactive-self-study-modules/adsorption/adsorption-simulation/)。

## 迁移状态

本页包含早期任务材料迁入的科学目标摘要和 V2 当前实现入口。运行只依赖 `phybench_v2` 注册表、求解器及内核；早期任务包不会作为 V2 的运行依赖。
