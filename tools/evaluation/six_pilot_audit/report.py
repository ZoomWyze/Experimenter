"""Compute delivery numbers from retained results; never encode expected pass counts."""
from pathlib import Path
from collections import defaultdict
from six_audit_artifacts import TASKS, read, write


def build(out):
    refs=read(out/'references/summary.json'); tests=read(out/'tests.json')
    pair=read(out/'paired-trajectories.json'); variants=read(out/'rc-all-variants.json')
    alts=read(out/'alternate-conditions.json'); feedback=read(out/'alternate-spectral_mixture_prep-feedback.json')
    probes=read(out/'probes.json'); static=read(out/'static.json'); assets=read(out/'assets.json')
    recovery=read(out/'baseline-recovery.json'); env=read(out/'environment.json')
    integrity=read(out/'delivery-integrity.json') if (out/'delivery-integrity.json').exists() else dict(passed=False,status='pending')
    groups=defaultdict(list)
    for r in refs['rows']: groups[(r['task'],r['level'],r['track'],r['true_fault'])].append(r)
    data=dict(reference=dict(total=refs['total'],success=refs['passed'],
                scientific=sum(r['scientific_result_correct'] for r in refs['rows']),
                evidence=sum(r['evidence_sufficient'] for r in refs['rows']),
                invalid=refs['invalid_submissions'],infra_errors=refs['infra_errors']),
              tests=tests,pair=dict(total=len(pair['rows']),passed=sum(r['passed'] for r in pair['rows'])),
              variants=dict(categories=len(variants['required']),total=len(variants['rows']),
                            passed=sum(r['success'] for r in variants['rows'])),
              alternatives=dict(initial_total=len(alts['rows']),initial_passed=sum(r['success'] for r in alts['rows']),
                 spectral_initial_total=sum(r['task']=='spectral_mixture_prep' for r in alts['rows']),
                 spectral_initial_passed=sum(r['success'] for r in alts['rows'] if r['task']=='spectral_mixture_prep'),
                 feedback_total=len(feedback['rows']),feedback_passed=sum(r['success'] for r in feedback['rows']),
                 sets_are_disjoint_statistics=True),
              probes=dict(total=probes['total'],passed=sum(r['passed'] for r in probes['rows'])),
              static_passed=static['passed'],assets_passed=assets['passed'],environment=env,
              delivery_passed=integrity['passed'],replay_total=len(integrity.get('replay',[])),
              replay_passed=sum(r['passed'] for r in integrity.get('replay',[])),
              grouped=[dict(task=k[0],level=k[1],track=k[2],true_fault=k[3],total=len(rows),
                  scientific=sum(r['scientific_result_correct'] for r in rows),
                  evidence=sum(r['evidence_sufficient'] for r in rows),success=sum(r['passed'] for r in rows),
                  invalid=sum(not r['valid_submission'] and not r['infra_error'] for r in rows),
                  infra_errors=sum(r['infra_error'] for r in rows),
                  budget_failures=sum('request_budget' in r['failed_gates'] for r in rows)) for k,rows in groups.items()])
    write(out/'verification-summary.json',data)
    table=[]
    for task in TASKS:
        rows=[r for r in refs['rows'] if r['task']==task]
        numeric=[r for r in rows if r['track']=='numeric']; visual=[r for r in rows if r['track']=='privileged_visual']
        paired=[r for r in pair['rows'] if r['task']==task]
        initial=[r for r in alts['rows'] if r['task']==task]
        alternate=f"初次 {sum(r['success'] for r in initial)}/{len(initial)}"
        if task=='spectral_mixture_prep': alternate+=f"；反馈批 {data['alternatives']['feedback_passed']}/{len(feedback['rows'])}"
        table.append(f"| {task} | {sum(r['passed'] for r in numeric)}/{len(numeric)} | {sum(r['passed'] for r in visual)}/{len(visual)} | {sum(r['passed'] for r in paired)}/{len(paired)} | {alternate} |")
    text=f'''# 六试点问题复核与整改（2026-11-19）

本轮本地验证：科学结果 {data['reference']['scientific']}/{refs['total']}、证据充分 {data['reference']['evidence']}/{refs['total']}、完整成功 {refs['passed']}/{refs['total']}；无效提交 {refs['invalid_submissions']}，infra_error {refs['infra_errors']}。最终交付逐例重放：{data['replay_passed']}/{data['replay_total']}，交付检查通过={integrity['passed']}。数字由原始结果计算，生成器为[report.py](../../tools/evaluation/six_pilot_audit/report.py)。

| 实验 | 数值参考 | 特权显示oracle | L1/L2同动作配对 | 替代条件（分别统计） |
| --- | --- | --- | --- | --- |
{chr(10).join(table)}

特权显示oracle通过CPU读取显示事件，没有RTX图片，没有模型请求，也没有实际图像送达。每例receipts.json明确记录actual_images_delivered=0；不能把oracle receipt解释成真实视觉读取。全部seed处于开发域，未运行正式评测、付费模型、服务器或服务部署。

## 逐项核查

| 项目 | 是否存在及处置 | 复核证据 |
| --- | --- | --- |
| H1 | 存在。旧720目录无原始产物，无法追溯补造。新批次逐例保存8类JSON及其哈希，独立全量重放核对；原批次不覆盖 | [参考汇总](references/summary.json)、[交付重放](delivery-integrity.json)、references下每例result/submission/transcript/events/displays/receipts/predictions/truth.json |
| M1 | 缺内容备份问题存在。搜索{{archives}}份本地冻结源码zip及{{loose}}个源码候选文件后，精确哈希恢复 {{recovered}}/{{targets}}；恢复的6项为spec.py。按旧before哈希和原git status交叉比对的口径，本轮定位22项，路径全列入清单；其中16项仍缺。不能将近似版本当原源码。本轮输入已完整备份，尚不能消除历史缺口 | [恢复清单](baseline-recovery.json)、[输入清单](input-inventory.json)、[输入内容](input-snapshot.zip) |
| M2 | 存在。原Python3.12.14运行路径缺失。新建Python {env['python'].split()[0]}解释器与固定版本依赖，OpenUSD真实导入/资产检查通过 | [环境](environment.json)、[安装日志](setup-python.log)、[安装脚本](../../tools/evaluation/setup_six_audit_python.ps1) |
| M3 | 存在。新检查从每例结果重算整份summary，验证完整覆盖，再重跑全部参考并逐项比较8类产物；模型/几何从原input哈希重新计算，统计来自结构化测试结果 | [交付检查](delivery-integrity.json)、[测试计数](tests.json)、[统计](verification-summary.json) |
| M4 | 存在。改为整段题面精确匹配、指定章节表头/完整白名单/无重复、链接锚点、公开合同与第6/7章和源码的审查快照绑定。英文语义隔离和阈值含义仍由源码对照审查，白名单仅阻止未复审漂移，不冒充自动语义证明 | [静态结果](static.json)、[审查合同快照](../../tools/evaluation/six_pilot_audit/reviewed_contracts.json) |
| M5 | 存在。旧baseline只有参考/错标签/字符串bool/超预算；矛盾周期和未送达报告由单元测试验证。已更正旧报告归因，新探针包含NaN/Inf、巨大整数、矛盾周期和未送达报告，每例保存输入和结果 | [新探针](probes.json)、probe-fixtures下原始文件 |
| L1/L2 | 存在。五张非重力卡移除重力专用提示；gravity移除光谱复制文案；spectral补全batch_revision句子 | 六张当前任务卡；本轮input-snapshot可比较 |
| L3 | 存在。重力现在要求差异索引精确等于首次释放全部正时间点，验证drop_id/高度身份一致，其余点完全相同 | [配对结果](paired-trajectories.json) |
| L4 | 存在。旧document-decisions已区分原始字节与加注记/修链的history派生副本；更正前元数据另存 | [原元数据备份](prior-audit-metadata.zip)、旧批次document-decisions.json |
| L5 | 存在。初次替代和反馈批单列；失败保留，分母不相加 | [初次替代](alternate-conditions.json)、[光谱反馈](alternate-spectral_mixture_prep-feedback.json) |
| L6 | 存在。新每例明确valid_submission/infra_error；RC同时记录初始真值故障及提交故障 | [参考汇总](references/summary.json)、[RC变体](rc-all-variants.json) |
| L7 | 存在。新清单用git ls-files --cached --others --exclude-standard覆盖跟踪和未跟踪相关内容，并保存字节；范围和排除项明确 | [输入清单](input-inventory.json)、[输出清单](output-inventory.json) |
| 源码：按difficulty分支 | 公开合同未违规，确有未来状态脱钩风险。四个证据门改按实际预中和、交叉组分、色散、增益/异常状态；改标签不改物理时证据检查不变 | core-tests.log中的test_unchanged_hidden_physics_controls_evidence_despite_level_label |
| 源码：巨大整数 | 已复现并修复finite遗漏OverflowError；正负10**400均按无效提交处理 | [反例](probes.json)、core-tests.log |
| 源码：RC单点可被网格吸收 | 属实，0.04 V联合拟合容差不能独立保证识别每个+0.045 V样本；公开L2原异常及两reset周期复核另行收紧，科学门检查真实故障及维修终态。未发现完整成功绕过，不随意收紧物理容差 | RC evidence.fault_evidence及[RC全类别](rc-all-variants.json) |
| 源码：pH同液独立复核 | 基础标定检查允许同液新采集，但prospective_validation已要求未用于所引标定的第三认证值；当前完整成功不存在同液替代第三标准绕过。保留基础重复的科学含义 | ph evidence.challenge_checks、prediction_contract；test_ph_two_standards_without_independent_validation_fail |
| 源码：Studio标题 | 存在人类盲态提示；六项选择器统一只显示L1/L2/L3，机制只在开发卡可查 | 六项studio.py |
| 源码：可选字段 | 原类型检查缺失。buffer可选标量、spectral可选浓度/两元素数组在submit及evaluator双入口检查；null/省略仍允许，不把估计当成品真值 | test_optional_compositions_reject_wrong_types_at_both_boundaries；公开contract |
| 信息：check_passing_region | 当前脚本确有旧score_components字段依赖，但实际只运行另五个旧评分实验，未包含这六项；不是当前六试点可触发故障。未改其他实验的开发夹具 | tools/evaluation/check_passing_region.py显式任务列表 |

## 验证及剩余限制

核心测试 {tests['core']['tests_run']} 项、失败 {tests['core']['failures']}、错误 {tests['core']['errors']}、跳过 {tests['core']['skipped']}；共享/旧协议测试 {tests['shared']['tests_run']} 项、失败 {tests['shared']['failures']}、错误 {tests['shared']['errors']}、跳过 {tests['shared']['skipped']}。见[核心日志](core-tests.log)、[共享日志](shared-tests.log)。另有[篡改拒绝回归](delivery-negative-tests.log)。

配对 {data['pair']['passed']}/{data['pair']['total']}；RC {data['variants']['categories']} 类 {data['variants']['passed']}/{data['variants']['total']}；反例 {data['probes']['passed']}/{data['probes']['total']}；[注册检查](registry.log)；USD/图片结构见[资产结果](assets.json)，共 {sum(r['usd'] for r in assets['rows'])} USD、{sum(r['images'] for r in assets['rows'])} 图片。Isaac内建MDL未由CPU解析，未取得真实RTX、真实图像送达、人工读图和模型行为证据。

历史审前源码缺失仍是不可追溯缺口；旧720例原始事件不会由本次新运行倒填。当前完整源码及工具在[验证源码包](validated-source.zip)，新产物关联六项remediation-source-manifest.json；旧manifest与历史结果保留原身份。正式评测和难度成功率排序不在本轮结论内。

## 复现

在仓库根目录使用PowerShell。以下命令包含实际解释器路径；OUT必须为新的运行目录，不能覆盖本轮证据。初次替代策略预期保留光谱失败，命令返回非零；此失败不应忽略或并入反馈批。

```powershell
& ./tools/evaluation/setup_six_audit_python.ps1
$auditPython = Join-Path $PWD '.runtime/audit-remediation312/python.exe'
$auditOut = 'runs/experiment-audit-six-pilots-reproduction-NEW'
& $auditPython tools/evaluation/check_six_prospective_references.py --output "$auditOut/references" --seeds 20
foreach ($layer in @('static','assets','pair','variants','alternatives','feedback','probes','regression','inventory')) {{
    & $auditPython tools/evaluation/audit_six_pilots.py $layer --output $auditOut
}}
'# Local reproduction' | Set-Content "$auditOut/README.md" -Encoding utf8
```

独立交付核验（不改写references；另写delivery-replay，必须完整重跑）：

```powershell
& $auditPython tools/evaluation/audit_six_pilots.py check --output $auditOut --seeds 20
```

检查器会核对复现目录README的本地链接。重新审查源码/第6、7章后方可更新reviewed_contracts.json，不能在运行static前自动刷新白名单来绕过漂移检查。
'''
    text=text.replace('{archives}',str(len(recovery['archives_checked']))).replace('{loose}',str(len(recovery.get('loose_files_checked',[])))).replace('{recovered}',str(len(recovery['recovered']))).replace('{targets}',str(len(recovery['targets'])))
    (out/'README.md').write_text(text,encoding='utf-8')
    return data


if __name__=='__main__':
    import sys
    build(Path(sys.argv[1]).resolve())
