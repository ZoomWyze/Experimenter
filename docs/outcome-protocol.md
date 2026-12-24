# 结果验收协议

现行要求以[实验规范](experiment-spec.md)为唯一语义入口；当前任务身份见[生成清单](current-status.md)。本页解释协议分派，不另设相反规则。

当前注册实验全部使用 scientific-result-only-v1、law-observation-2x2-v1，并在L1–L4双轨必交observation_review。

`complete_task_success = valid_submission AND budget_compliant AND scientific_result_correct`

最终科学结果包含任务所需结论/定量关系/真实产品或修复状态，以及观测可靠性判断。observation_review缺失或格式错误使提交无效；判断或定位错误使科学结果不合格。正常读数提交consistent及空列表。字段标识公开，私有真值和验收精度不公开。

普通测量表、解释、假设、预测和笔记可省略，格式或内容错误不覆盖科学结果。不要求最低采样、特定复测、证据ID、假设顺序或预测锁定；零采样情况下仍须提交正确的可靠性结果，真实产品/修复终态仍须合格。

两轨共用evaluator。全部科学验收容差、误差公式、聚合/归一化、边界和数值余量保留在开发者/evaluator侧，不进入模型输入。仪器单位、量程、分度、控制域和真实目标是公开实验说明，不属于评分精度。

首次有效提交冻结；200次请求包含无效调用和submit。超预算阻止完整成功，保留可判断科学布尔；API、截图、控制或必要产物失败单列infra_error。

passed、outcome.success与complete_task_success一致；score仅为0/1镜像；evidence_sufficient=null、evidence_status=not_assessed，无独立加权过程门。

## 历史兼容

core/outcomes.py、core/scoring.py和旧前瞻模块只服务对应旧版本/历史结果。旧结果不重标新版；不得先跑旧评分再包装当前布尔，也不得将当前必交observation_review误删为旧证据门。

验收至少覆盖四档双轨公开合同、缺失/格式拒绝、正确/错误可靠性判断、普通可选笔记不影响结果、隐藏精度、有限数/边界、预算/冻结和新旧消费者兼容。真实RTX/agent与发布另行记录。
