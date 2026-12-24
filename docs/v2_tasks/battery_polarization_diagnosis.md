# Battery Polarization Aging and Contact Fault Diagnosis（battery_polarization_diagnosis，V2）

该页描述当前 V2 注册任务的实现入口与公共评测合同。身份以 V2 快照和正式 50 题清单为准。

| 项目 | 当前值 |
| --- | --- |
| 任务类型 | diagnosis |
| 注册版本 | 1.12 |
| V2 求解器 | [BatteryPolarizationV2Lab](../../src/phybench_v2/tasks/battery_polarization_diagnosis.py) |
| V2 模块 | [battery_polarization_diagnosis.py](../../src/phybench_v2/tasks/battery_polarization_diagnosis.py) |
| 档位 | L1、L2、L3、L4 |
| 轨道 | cli、visual |
| 评测合同 | scientific-result-only-v1 |
| 复核合同 | required-scientific-review-v1 |

## 当前实现边界

运行时入口由 `phybench_v2.labs.open_task_lab` 分派。执行记录须同时标明本页注册版本、V2 内核版本、实际求解器与源码摘要。任务科学机制、公开操作和结果字段以链接的 V2 求解器及其注册合同为准。所有轨道和档位都必须提交 `observation_review`。私有验收精度不得进入题面、工具帮助或错误信息。

## V2 求解器说明

Fixed-SOC module with connector vs cell fault and optional nonlinear/slow relaxation (L3/L4).

## V2 公开目标与操作

**目标**：Complete the battery_polarization_diagnosis experiment using public instrument readings.

**公开操作说明**：Use the listed task operations to acquire evidence and submit the task result. Every final submission must include observation_review.

**V2 工具入口**：`lab_camera_inspect_station`, `lab_camera_inspect_view`, `lab_camera_overview`, `lab_dc_close_switch`, `lab_dc_open_switch`, `lab_dc_service`, `lab_dc_set_load`, `lab_dc_set_source`, `lab_dc_status`, `lab_kernel_status`, `lab_meter_events`, `lab_meter_replay`, `lab_op_calculate`, `lab_op_help`, `lab_op_read_pulse_response`, `lab_op_replace_element`, `lab_station_ports`, `lab_station_use`, `lab_wire_connect`, `lab_wire_disconnect`, `lab_wire_drive`, `lab_wire_status`, `submit`

## 科学目标与依据

以下目标和依据已复制到 V2 自有文档数据，保留作科学来源线索。历史版本的模型和交互合同不定义当前 V2 行为。正式评测前，应以 V2 求解器、当前公开合同和匹配版本的独立证据核实本节内容。

## 科学问题

1.7目标覆盖预负载conditioning_a、持续conditioning_s及开路rest_s后的测试负载，输入另含current_a,time_s。每次序列均从充分静置开始，不隐藏跨调用状态。L1线性RC传播；L3非线性快状态和因果分布式慢核携带负载历史。只提交无历史曲线不足以覆盖目标。公共题面不提示如何由瞬时压降定位。

固定25C、相同荷电态且充分静置的模块级脉冲诊断。L1为一阶戴维南响应，健康电芯体电阻是未知器件差异，总瞬时电阻在两种故障间有重叠，不能由单阈值确定故障。L3快支路采用对称Butler–Volmer电流过电位和工作点相关弛豫，慢支路为分布式弛豫的拉伸指数代理；不同电流下任意共享线性RC参数失配。需提交原始总成全域响应并实际更换责任模块，不能靠一个脉冲或标签完成。

Butler–Volmer与分布式弛豫是机理启发的约化模型。参数分布不是实测电芯标定，不能由模块响应唯一断言SEI或锂析出等微观成因。

### 实验出处与参考文献

原引综述梳理负极老化途径，补充论文讨论动态电压滞后建模。任务用电流脉冲与静置后的端电压区分模块故障。

- **原卡已引论文**　Agubra & Fergus（2013），[Lithium Ion Battery Anode Aging Mechanisms](https://doi.org/10.3390/ma6041310)，*Materials*。
- **补充论文**　He 等（2020），[Modeling of Dynamic Hysteresis Characters for the Lithium-Ion Battery](https://doi.org/10.1149/1945-7111/ab8b96)，*Journal of The Electrochemical Society*。

## 迁移状态

本页包含早期任务材料迁入的科学目标摘要和 V2 当前实现入口。运行只依赖 `phybench_v2` 注册表、求解器及内核；早期任务包不会作为 V2 的运行依赖。
