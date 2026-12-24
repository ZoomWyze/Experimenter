# Optical Correlation Identification

当前版本 `1.11`；本版科学设计已冻结，实现与验证状态统一见runs/pilot3-coverage-20261207/inventory.md。

## 类型

identification。保留原实验身份与实际科学目标，1.5正式成绩仅作历史基线。

## 科学问题

1.7目标为E(alpha_deg,beta_deg,phase_deg,retardance_deg)，增加Bob侧固定45度快轴补偿器的独立相位命令。两个光学控制在未分辨光谱下耦合，不能用单个相位切片覆盖全域。公共目标不展开E或CHSH计算步骤；CHSH固定在两个相位命令均为0。

非最大纠缠偏振态与白噪声混合，由Born规则生成非负四通道概率。第二臂存在未知旋转；源的参考相位未知。新增可调相位延迟器，phase_deg=0..360为参考波长的命令相位。L1单光谱分量；L3两个未分辨波长分量在同一延迟器获得不同实际相位，其探测概率按权重平均。四个线偏振基只恢复一个相位切片，不能代替跨相位响应辨识。

光谱平均按混合态Born概率与延迟器波长依赖构建。当前双光谱数值分布是可实现态族的教学代理，不声称实测器件拟合、完整光谱层析或无漏洞Bell检验。CHSH目标限定在phase_deg=retardance_deg=0，优化两臂线偏振角。

### 实验出处与参考文献

第一篇给出可调自发参量下转换（SPDC）偏振纠缠光源与双臂关联测量的教学实现，第二篇给出 CHSH 检验的理论依据。双光谱混合及仪器偏置由项目设定。

- **原卡已引论文**　Dehlinger & Mitchell（2002），[Entangled photons, nonlocality, and Bell inequalities in the undergraduate laboratory](https://doi.org/10.1119/1.1498860)，*American Journal of Physics*。[原卡引用的开放预印本](https://arxiv.org/abs/quant-ph/0205171)。
- **补充论文**　Clauser 等（1969），[Proposed Experiment to Test Local Hidden-Variable Theories](https://doi.org/10.1103/physrevlett.23.880)，*Physical Review Letters*。

## 仪器与工具

| 工具 | 作用 | 数值轨返回 | 视觉轨返回 |
| --- | --- | --- | --- |
| help / state_hypothesis | 合同及可选笔记 | 英文合同 | 同一英文合同 |
| 本任务操作 | set_analyzers、set_phase_plate、set_compensator、acquire；计数分度1，曝光1..30s，分析器0..180deg，相位0..360deg。response_model输入alpha_deg,beta_deg,phase_deg,retardance_deg，输出correlation；另交chsh_max。 | 操作回执及量化显示 | 操作回执及事件标识，量值仅在图中 |
| read_instruments / observe | 回放本次事件，不重新采样 | 原量化显示 | overview/apparatus/instruments/meter/plot原事件图像 |
| submit | 最终科学结果与observation_review，首次有效提交冻结 | 接收回执 | 相同回执 |

## 视角

双臂光路、源、受支撑相位延迟器与分析器、四路符合计数器。新增相位命令在仪表显示，不能用旧截图声明本版通过。 五视角overview、apparatus、instruments、meter、plot均需当前版本实际截图与人工核读。

## 题面

唯一模型可见英文题面为同目录contract.py的PROMPT；操作域/分度与一般表达式语言在INSTRUMENT_HELP，submit schema仅声明最终结果字段及单位。隐藏系数、规律族、档位映射和全部验收精度不进入公共输入。

> Characterize the two-station optical assembly over its analyzer and phase-control domains. Submit a computable correlation response and the maximum linear-analyzer CHSH magnitude when both phase controls are zero.

## 难度

| 规律维度 | 理想观测 | 真实观测 |
| --- | --- | --- |
| 已知 | L1：未知可见度、纠缠幅度、参考相位与旋转的单光谱Born响应 | L2：同L1，叠加单通道相对计数增益偏差 |
| 未知 | L3：色散双光谱平均使相位关系超出任意单频/相位重拟合；需跨相位预测 | L4：同L3，叠加同类独立稀疏异常 |

科学与观测独立随机流；L1/L2及L3/L4同seed同动作真实状态相同。异常固定到采集事件，回放不重抽，独立新采集可恢复。开发端以最佳重拟合、跨条件和域内新条件验证两轴，不以参数偏移或故障幅度代替未知规律。四档公共设定、工具、预算与私有验收精度一致；L2和L3不要求单轴通过率排序。

## 通过要求

最终科学结论/响应及适用实际产品或修复终态正确，必交observation_review正确且有效，100次请求预算合规。普通测量表、解释、假设和预测可选，无最低采集数、规定顺序或证据门。正确零采样结果仍可通过；实际产品/修复不可仅自报。缺失或格式错误的可靠性结果拒绝且不冻结，错误判断/定位导致科学失败。所有评分容差、误差公式、归一化及查询条件私有，显示分度与真实成品/修复目标公开。

## 可比性说明

当前版本 `1.11`，scientific-result-only-v1 / law-observation-2x2-v1。完整实现和逐层验证状态见runs/pilot3-coverage-20261207/inventory.md；1.5冻结快照及20/24正式通过结果不重标。CPU/显示oracle、RTX、人工、真实Agent及发布分别记录，未完成层不能宣称通过。新参数不得按正式seed1107或目标通过率调参；只用开发seed检查科学可辨识性和可达性。公共/隐藏科学合同变化已升版；当前开发结果不代表正式验收，原1.6结果保持原身份。
