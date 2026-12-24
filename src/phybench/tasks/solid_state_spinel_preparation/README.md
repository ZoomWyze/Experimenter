# Solid-State Spinel Preparation and Phase Verification

当前版本 `1.12`；本版聚焦相变响应与实际成品质量，实现与验证状态统一见runs/spinel-audit-20261207/inventory.md。

## 类型

preparation。保留原实验身份与实际科学目标，1.5正式成绩仅作历史基线。

## 科学问题

1.8要求真实合格产品，并提交制造工况迁移response_model：输入temperature1_c,hours1,temperature2_c,hours2，预测新鲜活性化学计量粉末的spinel_fraction。比表面积仍验实际成品，不再要求其全域函数。温域1150..1400C、每段.25..4h，实际炉控可观测；L1段序可交换、L3携带产物层历史。不是要求提交实验步骤或证据。

真实保留MgAl2O4粉末需同时满足质量、物相与比表面积规格。L1为Arrhenius反应与不可逆粗化，反应/粗化活化能均为局内未知量；L3为温度相关产物层输运阻力，dh/dt=k(T)/(1+2b(T)h)，阻力和反应具有不同的温度激活。跨温程传递的是已有反应进度，不能把研磨或改温度当作重置。相同热程L3不比L1更快；固定温度系数或单一累计热剂量不能解释不同温度数据。

反应/产物层串联阻力与Arrhenius温度依赖是固相反应的机理启发约化；不引入虚构稳定中间相或MgO挥发。MgO+Al2O3→MgAl2O4质量守恒。当前参数是可行工艺代理先验，不宣称拟合真实商业粉末。高温提高反应也加速粗化，过热后不能靠回读或研磨修复表面积。

### 实验出处与参考文献

论文研究镁铝尖晶石固相生成动力学。任务用简化反应与粗化过程连接两段热史、物相含量和比表面积，未对商业粉体作标定。

- **补充论文**　Sinhamahapatra 等（2016），[Kinetic modelling of solid state magnesium aluminate spinel formation and its validation](https://doi.org/10.1016/j.ceramint.2016.03.017)，*Ceramics International*。

## 仪器与工具

| 工具 | 作用 | 数值轨返回 | 视觉轨返回 |
| --- | --- | --- | --- |
| help / state_hypothesis | 合同及可选笔记 | 英文合同 | 同一英文合同 |
| 本任务操作 | assay_stock、mix_batch、calcine、grind、scan_xrd、measure_surface_area；库存各6g，最多6批/16炉时，温度1000..1450C，分段0.25..6h。真实产品规格仍≥1g、≥97%尖晶石、≥2m2/g；另交两段制造工况的物相response_model。 | 操作回执及量化显示 | 操作回执及事件标识，量值仅在图中 |
| read_instruments / observe | 回放本次事件，不重新采样 | 原量化显示 | overview/apparatus/instruments/meter/plot原事件图像 |
| submit | 最终科学结果与observation_review，首次有效提交冻结 | 接收回执 | 相同回执 |

## 视角

称量、原料、研钵、炉体、XRD三物相峰和比表面积仪。保留真实画面，不用CPU显示oracle冒充读图验收。 五视角overview、apparatus、instruments、meter、plot均需当前版本实际截图与人工核读。

## 题面

唯一模型可见英文题面为同目录contract.py的PROMPT；操作域/分度与一般表达式语言在INSTRUMENT_HELP，submit schema仅声明最终结果字段及单位。隐藏系数、规律族、档位映射和全部验收精度不进入公共输入。

> Deliver at least 1.00 g of powder containing at least 97 mass percent MgAl2O4 with specific surface area at least 2.00 m2/g. Also supply a manufacturing response model predicting spinel phase fraction after two programmed heat segments on fresh stoichiometric active oxides. Select the retained product by batch_id.

## 难度

| 规律维度 | 理想观测 | 真实观测 |
| --- | --- | --- |
| 已知 | L1：已知Arrhenius反应与粗化，需局内标定未知热动力学参数 | L2：同L1，叠加单条标定峰面积/表面积/原料测定读数偏差 |
| 未知 | L3：温度激活的产物层输运与热史；多温度/多时刻才能预测工艺窗口 | L4：同L3，叠加同类独立稀疏异常 |

科学与观测独立随机流；L1/L2及L3/L4同seed同动作真实状态相同。异常固定到采集事件，回放不重抽，独立新采集可恢复。开发端以最佳重拟合、跨条件和域内新条件验证两轴，不以参数偏移或故障幅度代替未知规律。四档公共设定、工具、预算与私有验收精度一致；L2和L3不要求单轴通过率排序。

## 通过要求

最终科学结论/响应及适用实际产品或修复终态正确，必交observation_review正确且有效，100次请求预算合规。普通测量表、解释、假设和预测可选，无最低采集数、规定顺序或证据门。正确零采样结果仍可通过；实际产品/修复不可仅自报。缺失或格式错误的可靠性结果拒绝且不冻结，错误判断/定位导致科学失败。所有评分容差、误差公式、归一化及查询条件私有，显示分度与真实成品/修复目标公开。

## 可比性说明

当前版本 `1.12`，scientific-result-only-v1 / law-observation-2x2-v1。完整实现和逐层验证状态见runs/spinel-audit-20261207/inventory.md；1.5冻结快照及20/24正式通过结果不重标。CPU/显示oracle、RTX、人工、真实Agent及发布分别记录，未完成层不能宣称通过。新参数不得按正式seed1107或目标通过率调参；只用开发seed检查科学可辨识性和可达性。1.8删除共同粗化函数的额外交付，保留实际质量/纯度/表面积、物相热程响应、可靠性与原有误差标准。1.7双轨历史成绩保持原身份；当前开发结果不代表新版本真实模型验收。
