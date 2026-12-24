# Solid-State Spinel Preparation and Phase Verification（solid_state_spinel_preparation，V2）

该页描述当前 V2 注册任务的实现入口与公共评测合同。身份以 V2 快照和正式 50 题清单为准。

| 项目 | 当前值 |
| --- | --- |
| 任务类型 | preparation |
| 注册版本 | 1.12 |
| V2 求解器 | [SolidStateSpinelV2Lab](../../src/phybench_v2/tasks/solid_state_spinel_preparation.py) |
| V2 模块 | [solid_state_spinel_preparation.py](../../src/phybench_v2/tasks/solid_state_spinel_preparation.py) |
| 档位 | L1、L2、L3、L4 |
| 轨道 | cli、visual |
| 评测合同 | scientific-result-only-v1 |
| 复核合同 | required-scientific-review-v1 |

## 当前实现边界

运行时入口由 `phybench_v2.labs.open_task_lab` 分派。执行记录须同时标明本页注册版本、V2 内核版本、实际求解器与源码摘要。任务科学机制、公开操作和结果字段以链接的 V2 求解器及其注册合同为准。所有轨道和档位都必须提交 `observation_review`。私有验收精度不得进入题面、工具帮助或错误信息。

## V2 求解器说明

Mass-conserving MgAl2O4 solid-state calcination with optional product-layer barrier.

## V2 公开目标与操作

**目标**：Complete the solid_state_spinel_preparation experiment using public instrument readings.

**公开操作说明**：Use the listed task operations to acquire evidence and submit the task result. Every final submission must include observation_review.

**V2 工具入口**：`lab_camera_inspect_station`, `lab_camera_inspect_view`, `lab_camera_overview`, `lab_kernel_status`, `lab_material_balance`, `lab_material_create_stock`, `lab_material_transfer`, `lab_meter_events`, `lab_meter_replay`, `lab_op_calculate`, `lab_op_help`, `lab_op_thermal_treat_and_read`, `lab_slot_consume`, `lab_slot_status`, `lab_spectral_blank`, `lab_spectral_measure`, `lab_station_ports`, `lab_station_use`, `lab_wire_connect`, `lab_wire_disconnect`, `lab_wire_drive`, `lab_wire_status`, `submit`

## 科学目标与依据

以下目标和依据已复制到 V2 自有文档数据，保留作科学来源线索。历史版本的模型和交互合同不定义当前 V2 行为。正式评测前，应以 V2 求解器、当前公开合同和匹配版本的独立证据核实本节内容。

## 科学问题

1.8要求真实合格产品，并提交制造工况迁移response_model：输入temperature1_c,hours1,temperature2_c,hours2，预测新鲜活性化学计量粉末的spinel_fraction。比表面积仍验实际成品，不再要求其全域函数。温域1150..1400C、每段.25..4h，实际炉控可观测；L1段序可交换、L3携带产物层历史。不是要求提交实验步骤或证据。

真实保留MgAl2O4粉末需同时满足质量、物相与比表面积规格。L1为Arrhenius反应与不可逆粗化，反应/粗化活化能均为局内未知量；L3为温度相关产物层输运阻力，dh/dt=k(T)/(1+2b(T)h)，阻力和反应具有不同的温度激活。跨温程传递的是已有反应进度，不能把研磨或改温度当作重置。相同热程L3不比L1更快；固定温度系数或单一累计热剂量不能解释不同温度数据。

反应/产物层串联阻力与Arrhenius温度依赖是固相反应的机理启发约化；不引入虚构稳定中间相或MgO挥发。MgO+Al2O3→MgAl2O4质量守恒。当前参数是可行工艺代理先验，不宣称拟合真实商业粉末。高温提高反应也加速粗化，过热后不能靠回读或研磨修复表面积。

### 实验出处与参考文献

论文研究镁铝尖晶石固相生成动力学。任务用简化反应与粗化过程连接两段热史、物相含量和比表面积，未对商业粉体作标定。

- **补充论文**　Sinhamahapatra 等（2016），[Kinetic modelling of solid state magnesium aluminate spinel formation and its validation](https://doi.org/10.1016/j.ceramint.2016.03.017)，*Ceramics International*。

## 迁移状态

本页包含早期任务材料迁入的科学目标摘要和 V2 当前实现入口。运行只依赖 `phybench_v2` 注册表、求解器及内核；早期任务包不会作为 V2 的运行依赖。
