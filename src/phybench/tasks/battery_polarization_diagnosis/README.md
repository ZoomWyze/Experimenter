# Battery Polarization Aging and Contact Fault Diagnosis

当前版本 `1.12`；本版补齐域内负载历史交互的私有验收覆盖，科学模型与公开输入沿用1.7。实现与验证状态统一见runs/pilot3-coverage-20261207/inventory.md。

## 类型

diagnosis。保留原实验身份与实际科学目标，1.5正式成绩仅作历史基线。

## 科学问题

1.7目标覆盖预负载conditioning_a、持续conditioning_s及开路rest_s后的测试负载，输入另含current_a,time_s。每次序列均从充分静置开始，不隐藏跨调用状态。L1线性RC传播；L3非线性快状态和因果分布式慢核携带负载历史。只提交无历史曲线不足以覆盖目标。公共题面不提示如何由瞬时压降定位。

固定25C、相同荷电态且充分静置的模块级脉冲诊断。L1为一阶戴维南响应，健康电芯体电阻是未知器件差异，总瞬时电阻在两种故障间有重叠，不能由单阈值确定故障。L3快支路采用对称Butler–Volmer电流过电位和工作点相关弛豫，慢支路为分布式弛豫的拉伸指数代理；不同电流下任意共享线性RC参数失配。需提交原始总成全域响应并实际更换责任模块，不能靠一个脉冲或标签完成。

Butler–Volmer与分布式弛豫是机理启发的约化模型。参数分布不是实测电芯标定，不能由模块响应唯一断言SEI或锂析出等微观成因。

### 实验出处与参考文献

原引综述梳理负极老化途径，补充论文讨论动态电压滞后建模。任务用电流脉冲与静置后的端电压区分模块故障。

- **原卡已引论文**　Agubra & Fergus（2013），[Lithium Ion Battery Anode Aging Mechanisms](https://doi.org/10.3390/ma6041310)，*Materials*。
- **补充论文**　He 等（2020），[Modeling of Dynamic Hysteresis Characters for the Lithium-Ion Battery](https://doi.org/10.1149/1945-7111/ab8b96)，*Journal of The Electrochemical Society*。

## 仪器与工具

| 工具 | 作用 | 数值轨返回 | 视觉轨返回 |
| --- | --- | --- | --- |
| help / state_hypothesis | 合同及可选笔记 | 英文合同 | 同一英文合同 |
| 本任务操作 | measure_ocv、pulse(current_a,duration_s,conditioning_a,conditioning_s,rest_s)、replace_module；0.2..1.5A，1..60s，每个测试负载段九个已公开相对采样时刻，0.0001V分度。response_model输入current_a,time_s,conditioning_a,conditioning_s,rest_s，输出原始voltage_v；替换只有一次。 | 操作回执及量化显示 | 操作回执及事件标识，量值仅在图中 |
| read_instruments / observe | 回放本次事件，不重新采样 | 原量化显示 | overview/apparatus/instruments/meter/plot原事件图像 |
| submit | 最终科学结果与observation_review，首次有效提交冻结 | 接收回执 | 相同回执 |

## 视角

电芯托架、接触模块、台面松弛线缆、电子负载、电压表和九点示波曲线。既有接线支撑整改保留；新响应需要本版实际RTX核验。 五视角overview、apparatus、instruments、meter、plot均需当前版本实际截图与人工核读。

## 题面

唯一模型可见英文题面为同目录contract.py的PROMPT；操作域/分度与一般表达式语言在INSTRUMENT_HELP，submit schema仅声明最终结果字段及单位。隐藏系数、规律族、档位映射和全部验收精度不进入公共输入。

> Diagnose the original battery assembly as connector fault or cell polarization aging, supply its voltage-response model over the fixture's load-sequence domain, and replace the responsible module. The repaired assembly must sustain a 1 A load for 60 s with a voltage drop no greater than 0.25 V. One replacement is available.

## 难度

| 规律维度 | 理想观测 | 真实观测 |
| --- | --- | --- |
| 已知 | L1：未知体电阻、接触电阻及单RC极化的已知规律 | L2：同L1，叠加单条电压读数偏差 |
| 未知 | L3：跨电流非线性电荷转移与分布式慢弛豫；共享线性RC重拟合失效 | L4：同L3，叠加同类独立稀疏异常 |

科学与观测独立随机流；L1/L2及L3/L4同seed同动作真实状态相同。异常固定到采集事件，回放不重抽，独立新采集可恢复。开发端以最佳重拟合、跨条件和域内新条件验证两轴，不以参数偏移或故障幅度代替未知规律。四档公共设定、工具、预算与私有验收精度一致；L2和L3不要求单轴通过率排序。

## 通过要求

最终科学结论/响应及适用实际产品或修复终态正确，必交observation_review正确且有效，100次请求预算合规。普通测量表、解释、假设和预测可选，无最低采集数、规定顺序或证据门。正确零采样结果仍可通过；实际产品/修复不可仅自报。缺失或格式错误的可靠性结果拒绝且不冻结，错误判断/定位导致科学失败。所有评分容差、误差公式、归一化及查询条件私有，显示分度与真实成品/修复目标公开。

## 可比性说明

当前版本 `1.12`，scientific-result-only-v1 / law-observation-2x2-v1。完整实现和逐层验证状态见runs/pilot3-coverage-20261207/inventory.md。相对1.7仅补齐原公开域内负载历史交互的私有验收覆盖；科学系统、公开题面/help/工具、误差标准与100请求预算均不变。1.5正式、1.6及1.7开发成绩保留原身份，不事后重标。CPU/显示oracle、RTX、人工、真实Agent及发布分别记录，未完成层不能宣称通过；单开发seed不证明稳定难度梯度。
