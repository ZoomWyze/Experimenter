# spectral_mixture_prep 配置入口

由update_current_status.py生成。当前任务版本以[注册身份](../spec.py)及[生成状态页](../../../../../docs/current-status.md)为准；科学/可靠性规则见[任务卡](../README.md)。

model.py及其loader决定运行时读取哪些参数文件，不按最大文件名自动选择。下表版本是文件自身身份，不等于当前任务版本；沿用参数文件不改变当前必交可靠性结果和隐藏验收精度政策。旧参数/历史索引内容保持原身份。

| 文件 | 文件自身标注版本 |
| --- | --- |
| [evidence_v3.json](evidence_v3.json) | 3.0 |
| [prospective_v4.json](prospective_v4.json) | 4.0 |
| [prospective_v4_1.json](prospective_v4_1.json) | 4.1 |
| [prospective_v4_2.json](prospective_v4_2.json) | 4.2 |
| [result_only_v5_0.json](result_only_v5_0.json) | 5.0 |
| [result_only_v5_1.json](result_only_v5_1.json) | 5.1 |
| [result_only_v6_0.json](result_only_v6_0.json) | 6.0 |
| [result_only_v6_1.json](result_only_v6_1.json) | 7.1 |
| [result_only_v7_5.json](result_only_v7_5.json) | 7.5 |

全部四档双轨必交observation_review；普通笔记可选。验收精度只留私有evaluator；仪器单位、分度和控制域仍公开。
