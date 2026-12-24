"""Build this batch's four review documents, scoped diff and evidence hashes."""
import difflib,hashlib,json,re,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
B=ROOT/'runs/experiment-audit-20261124-diagnosis-fifth-two'
TASKS=('coupled_assay_diagnosis','reactor_mixing_diagnosis')
def read(name):return json.loads((B/name).read_text(encoding='utf8'))
def write(name,value):(B/name).write_text(value.strip()+'\n',encoding='utf8')
def main():
    tests=read('tests-invocation.json');matrix=read('reference-matrix.json');independent=read('independent-matrix.json');science=read('science-matrix.json');guess=read('guessing.json')
    ids=sorted(set(tests['test_ids']));assert tests['exit_code']==0 and len(ids)==tests['tests_run']
    assert len(matrix)==320 and len(independent)==64 and len(science)==96
    assert all(r['success'] and r['valid'] and r['budget'] for r in matrix+independent)
    for job in ('tests','validation','guessing','assets','entrypoints','contracts'):
        assert read(job+'-command.json')['exit_code']==0,job
    assert all(r['exit_code']==0 for r in read('validation-steps.json'))
    assert all(r['exit_code']==0 for r in read('repository-checks/exit.json'))
    assert read('live-contract-command.json')['exit_code']==0
    assert read('live-contract-delivery-command.json')['exit_code']==0
    assert read('delivery-source-check-scope.json')['task_and_shared_runtime_sources_match']
    assert read('scoped-diff-check-final.json')['exit_code']==0
    assert read('registry-final-check.json')==dict(tasks=50,four_levels=49,diagnosis=11,diagnosis_migrated=10)
    entries=read('entrypoint-runs/invocation.json')['rows']
    assert len(entries)==2 and all(r['passed'] and r['valid'] and r['level']=='L4' for r in entries)
    assert sum(r['denominator'] for r in guess)==3200
    actual=sorted({(r['task'],r['level'],r['visual']) for r in read('tests-coverage.json') if r['task'] in TASKS});assert len(actual)==16
    write('test-ledger.json',json.dumps(dict(unique_count=len(ids),test_ids=ids,executions=tests['tests_run'],actual_task_level_track=actual,
        pilot_executions_not_added=True,subtests_and_seed_matrices_not_added=True),indent=2))
    scientific_rows=[]
    for task in TASKS:
        group=[r for r in science if r['task']==task]
        assert all(r['reference_success'] and r['baseline_minimax_error']>r['baseline_gate'] and r['corrected_domain_error']<=r['corrected_gate'] and r['corrected_normal_prediction_error']<=r['normal_quantization_halfwidth']+1e-8 for r in group)
        scientific_rows.append(f"| {task} | {min(r['baseline_minimax_error'] for r in group):.9g} {group[0]['baseline_units']} | {group[0]['baseline_gate']} {group[0]['baseline_units']} | {max(r['corrected_domain_error'] for r in group):.9g} | {group[0]['corrected_gate']} |")
    guesses=[]
    for task in TASKS:
        for level in ('L1','L2','L3','L4'):
            group=[r for r in guess if r['task']==task and r['level']==level]
            guesses.append(f"| {task} | {level} | {next(r['successes'] for r in group if r['mode']=='textbook')}/200 | {next(r['successes'] for r in group if r['mode']=='random')}/200 |")
    write('report.md',f'''
# 第五批诊断实验：供审核

本批完成 **耦合酶促测定异常诊断3.0**、**非理想混合反应器诊断3.0** 的完整L1–L4与仅最终科学结果整改。{len(ids)}项唯一测试、320/320主参考、64/64独立seed、96/96科学证书通过，参考最多{max(r['calls'] for r in matrix+independent)}/100请求。当前状态为本地审核候选；RTX、人工像素核读、真实agent双轨与发布未运行。

先看[酶促任务卡](../../src/phybench/tasks/coupled_assay_diagnosis/README.md)、[反应器任务卡](../../src/phybench/tasks/reactor_mixing_diagnosis/README.md)、[本批差异](review.patch)；输入与边界见[inventory](inventory.md)、[session-summary](session-summary.md)、[remaining-work](remaining-work.md)。改前源码/资产/合同在[before](before/)，原工作树状态见[input.json](input.json)。

## 实际设计与变化

| 任务 | L1 已知＋理想 | L2 已知＋真实 | L3 未知＋理想 | L4 未知＋真实 |
| --- | --- | --- | --- | --- |
| 耦合酶促 | 随机正常/低容量报告酶，与内在rapid/slow活化组合；单调Michaelis-Menten基准 | 同seed同科学参数；每新trace12%概率只在一个非零时刻加±0.04..0.07 AU | 报告酶底物抑制v2=c*d*I/(0.05+I+q*I²)，q8..15 /mM；原单调族失败 | 同L3物理/样品/资源，叠加同类稀疏错误 |
| 反应器 | 随机none或reagent/mixer/circulation单故障，仍用共享常系数有限池模型 | 同seed同物理状态；每新acquire12%概率只改中/终点A或惰性物一个游标，±0.04..0.07 mol/L | 口袋交换h_eff=h/(1+alpha*s)，alpha2..4 L/mol；常系数线性缩放族失败 | 同L3真实参数/动力学，叠加同类游标错误 |

两者科学流[seed,110131]/[seed,110231]与观测流[seed,event,5110131]/[seed,event,5110231]分离。L1/L3仅正常量化（酶促0.001 AU，反应器0.0001 mol/L）；无额外随机噪声。原显示事件固定，回看不重抽，新采集可正常；12%不是每局配额。初始诊断对象故障与额外显示错误分开采样。四档题面、schema、工具、公开设置、预算与结果容差相同。

旧2.0的L3主要改变原参数、叠加旧故障，且强制对照/预测/维修时序。本批新增结构关系，并将诊断及函数结果改为submit直接报告；不先运行旧评分器再包装。原始科学答案读取initial，维修终态独立读取current。靶酶慢活化是样品属性，报告酶维修保持vmax/tau。

反应器新增了公开 **零进料** 和 **0.05..0.30 mol/L可调惰性脉冲**，用于隔离线性缩放与未知物性影响；所有档共享。初稿0.001 mol/L分度下，口袋全域函数8%目标不能稳定辨识，见smoke/smoke-v2失败。最终将数值显示和真实表格文本同步升级为 **0.0001 mol/L**，并用不同演化时间提高辨识性；结果8%门保持不变。旧USD/贴图未重建，当前四位小数仍待RTX像素验收。

## 最终验收表

| 实验 / 必要条件 | 实际判据与真值来源 |
| --- | --- |
| 酶促原始分类 | reporter_state为healthy/reduced_capacity/substrate_inhibition，activation为rapid/slow；精确匹配原始状态 |
| 酶促vmax/activation_s | 原始vmax相对误差≤8%；tau绝对误差≤max(2 s,20%原始tau) |
| reporter_rate_coefficients=[b0,b1,b2] | r(I)=I/(b0+b1*I+b2*I²) mM/s，系数单位s、s/mM、s/mM²；整个I=0.01..1 mM最大相对速率误差≤8% |
| 酶促真实终态 | 实际容量0.04..0.06 mM/s；全域速率距该实际容量的健康模型≤8%；靶酶vmax/tau未改变 |
| 反应器原始fault | none/reagent/mixer/circulation/concentration_dependent_circulation精确正确 |
| 反应器k/m | 原始reaction_rate相对误差≤8%，mixing_l_min≤10% |
| pocket_resistance_coefficients=[a,b] | h(s)=1/(a+b*s) L/min；a单位min/L、b单位min/mol；s为池2与口袋各A+B+P+惰性物浓度之和，整个s=0..2 mol/L最大相对误差≤8% |
| 反应器真实终态 | 实际k/m处正常范围，h(0)0.16..0.24 L/min，整个同域h(s)距h(0)≤8%；液体组成不限 |
| 有效性 / 执行 | 必要有限JSON数、合法分类/向量长度，分母在全域正且有限；首个有效提交冻结；所有请求≤100 |
| 可选笔记 | measurements/reasoning、假设/预测/异常说明/证据ID可缺失、错格式或虚构，均不改变成功 |

完整成功=有效提交∧预算合规∧全部适用最终科学条件正确。分母正性、端点及速率比的导数根用于连续域检查，包含未测条件；接受科学等价或合格舍入，不强求唯一系数。边界包含、误差比较1e-12算术余量；不可计算函数可重试。首个科学错误但有效答案也冻结；超预算保留可判定科学布尔。evidence_sufficient=null/not_assessed，score为成功0/1，无权重/过程分。

删除诊断/预测锁定、HOLDOUT保留条件、固定VALIDATION、最低样本/重复/单因素覆盖、测量表匹配、异常对照、图像送达及指定维修路线。replace_reporter/maintain没有诊断前提；start_validation只为可选资源锁定。正确结果零采集也可通过；真实试剂/模块仍须健康。没有把旧report或lock真假当科学结果。L2/L4成功不证明执行过异常排查。

## 全基准族排除与新条件函数检查

每实验L3/L4×24个开发seed（0..19、71/137/503/917），共96条。证书使用独立准备与新条件，并针对整个基准模型族，而非某组标称参数。

酶促：相同报告剂量0.5、时长20 s，6个初始I浓度各2份challenge。对于任意正容量和正Km的Michaelis-Menten报告酶，同一时间产生P随初始I单调不减；vmax和tau在challenge中不参与。保序线性规划允许任意非递减响应，比全部合法参数重拟合更宽，仍不能解释底物抑制的数据。没有限制容量/Km于原采样范围或允许每条观察独立物理参数。独立ODE核验challenge积分、反应守恒和预孵育作用。

反应器：零反应物下4个惰性脉冲，相同流量/转速，多个相同演化时刻与独立新显示。任意共享常k/m/h的基准在此均为线性系统，对惰性脉冲幅度严格成比例。LP允许每个时刻各自任意比例系数，是整个基准的超集，无原参数抽样界约束；最佳拟合仍失败。有限池守恒、化学计量、连续/分段演化、排放与维修不清空液体另有回归。

| 任务 | 基准最佳残差最小值 | 正常半分度排除界 | 修正连续域最大相对误差 | 结果门 |
| --- | --- | --- | --- | --- |
{chr(10).join(scientific_rows)}

半分度是基准残差界；速率/流量全域相对误差是函数答案门；实际终态另检。三者没有混为一个指标。两者L3/L4使用相同8%函数门；本批没有为L4放宽。仪器分度依据可辨识性缺口做了实际同步升级，未通过放宽结果门掩盖缺口。连续参数空间的最坏估计误差未作理论保证，局部多seed可行性与正常量化误差逐条留证。

开发端异常事件标记仅用于证书隔离正常显示，不输入参考推断；参考策略只读受扰量化显示和公开控制。函数验收包含未采I/s，不局限参考训练点；原始模型域内可辨识性由跨准备/反应及惰性挑战实现，不偷偷评不可观测外推。证书属于开发设计验证，不是agent必须提交同样取证过程。原始[science-matrix](science-matrix.json)、[validation-steps](validation-steps.json)。

## 本地验证范围

| 层 | 本批结果 | 原始记录与限制 |
| --- | --- | --- |
| 唯一unittest | {len(ids)}/{len(ids)}，完整TestCase.id去重 | [tests.log](tests.log)、[test-ledger](test-ledger.json)；试跑、subTest、seed矩阵不叠加 |
| 实际档位覆盖 | 2任务×4档×数值/视觉构造共16组合 | [tests-coverage](tests-coverage.json)，不是只读循环源码 |
| 主参考 | 320/320 | [reference-matrix](reference-matrix.json)，20seed×两任务×四档×两接口 |
| 独立seed | 64/64 | [independent-matrix](independent-matrix.json)，71/137/503/917 |
| L4组合单独运行 | 主80/80＋独立16/16 | 上述矩阵按level过滤，不用L2/L3拼接 |
| 有意义替代策略 | 酶促不同底物/预孵育；反应器不同持续时间，四档通过 | tests中的alternative_conditions_fit_valid_results |
| 实际L4 runner | 两项通过，真实保存结果/轨迹/看板 | [entrypoint-runs](entrypoint-runs/invocation.json) |
| Studio / numerical / ps1→sh | 离线四档、合同同源、工具隔离、L4实际绑定/转发stub通过 | 主回归；没有WSL/模型/网络调用 |
| USD依赖与表格映射 | 两场景通过，反应器四小数由事件映射验证 | [asset-audit](asset-audit.json)；酶促OmniGlass.mdl需Isaac，CPU未解析 |
| 注册/插件/仓库 | 三项exit=0 | [repository-checks](repository-checks/exit.json)，实际工作树执行 |
| 冻结合同 | 当前3.0四档、结果语义及全部依赖hash核对通过 | [contracts-command](contracts-command.json)、[live-contract-command](live-contract-command.json) |
| 当前RTX/人工核读/真实agent/发布 | 未运行 | [remaining-work](remaining-work.md) |

主/独立384条均有效、预算合规、infra_error=0；显示oracle不识读像素。Windows隔离测试验证不可用时infra_error，不能称为真实Linux候选执行。运行保留evaluator源冻结，未用旧历史通过代替当前版本。

## 零采集猜测基线

每格200个开发seed，课本/随机两策略，共3200条有效提交；不测量、不维修，配对档的随机答案相同。所有碰巧正确答案接受，不因缺证据拒绝。原始[guessing.json](guessing.json)。

| 任务 | 档位 | 课本 / 200 | 随机 / 200 |
| --- | --- | --- | --- |
{chr(10).join(guesses)}

正常分支猜中风险作为结果协议的接受集合明确报告，不恢复最低采集门，也不据猜测率推断真实agent区分度。

## 身份、失败与后续

最终科学源码为`.runtime/diagnosis-fifth-review-v4`，[manifest](diagnosis-fifth-review-v4-manifest.json)、[identity-check](identity-check.json)记录身份。主矩阵、独立seed、科学证书按同一源码顺序运行，公共显示数据相同时复用拟合计算缓存；键为完整显示值与实验条件，绝不使用seed、隐藏参数或异常标记。所有局仍实际执行完整仪器操作，再以显示数据求结果，缓存不减少工具请求或跳过评估。

初稿smoke、smoke-v2在反应器全域精度上失败；pilot-scientific-tests中替代策略亦失败。修正了已知族选择、采样时刻与仪器分度，结果门保持8%；smoke-v3与pilot-v3-tests保留其源码身份，不能叠加为最终通过。临时定位运行的终端输出不冒充冻结证据；最终每项命令、cwd、解释器、线程限制、选择范围和退出码在*-command/*-invocation中实际记录。所有已完成episode保持独立目录，不原地覆盖。

当前注册50实验、49项四档；诊断11项中10项已迁移，水果氨基酸诊断尚未迁移。当前任务/资产/配置/索引同步；旧批次报告与成绩原样保留。用户审核及未运行层见[remaining-work](remaining-work.md)，续做身份见[session-summary](session-summary.md)。
''')
    write('inventory.md','''
# 本批输入、范围与逐项清单

本批仅coupled_assay_diagnosis和reactor_mixing_diagnosis；原始cwd、git状态及授权边界见[input.json](input.json)。开始前有大量未提交工作；before保存实际原件，不以HEAD差异冒充本批改动。没有新增实验、付费模型评测、远端部署或服务/GPU操作。

| 任务 | 改前身份 | 当前身份 | 本地状态 |
| --- | --- | --- | --- |
| coupled_assay_diagnosis | 2.0、scientific-outcome-v1、L1–L3、预测/证据门 | 3.0、scientific-result-only-v1、law-observation-2x2-v1、L1–L4 | 审核候选 |
| reactor_mixing_diagnosis | 同为2.0原前瞻/证据合同 | 同为3.0新四档协议；仪器0.0001 mol/L、可调脉冲与零进料 | 审核候选 |

| 路径 | 当前处理与历史边界 |
| --- | --- |
| spec/model/configs/robot_free/contract/evaluator/studio/reference_agent | 当前3.0运行链，显式result_only_v3.json；初始真值与实际终态分开 |
| 旧model/contract/evaluator/studio等 | 完整改前件在before/src；旧HOLDOUT/VALIDATION/commit语义不注入新任务 |
| 两轨starter | 当前结果合同和可选笔记，无旧过程门 |
| reactor assets.py | 实时浓度表四位小数，与数值仪器同精度 |
| assets两目录的USD/纹理/导出 | 原字节保留，README和source关联更新不是重建或RTX通过 |
| tests/unit三个专用旧套件 | 原件before/tests；迁移为守恒、状态、终态与仅结果测试 |
| 新专项/入口测试 | 盲化、两轴配对、异常、连续域、边界/冻结/预算、替代策略及实际runner |
| scientific-contracts两JSON | 当前版本/协议/schema/最终科学条件/共享依赖hash；改前合同before/docs |
| 根/实验/诊断/架构/开发索引 | 当前50任务/49四档/10诊断迁移；共享全文不强归属本批 |
| 前四批runs | 保留历史，不执行其finalize或重标成绩 |

[registry.json](registry.json)给全注册清单，[changed-files](changed-files.json)和[review.patch](review.patch)给本批可归属差异。当前科学权威入口仍是两任务卡，批次报告仅为证据；全库旧测试未声明通过。
''')
    write('session-summary.md',f'''
# 本次实际完成与续做入口

两项完成3.0、四档二维与仅最终结果，本地{len(ids)}项唯一测试、384参考、96科学证书、3200猜测分别统计。最终包`.runtime/diagnosis-fifth-review-v4`，Python为`.runtime/audit-remediation312/python.exe`（3.12.10）。

实际命令和结果见*-command.json、*-invocation.json；主/独立/科学顺序步骤另见[validation-steps](validation-steps.json)。共享公共数据拟合缓存只复用相同显示/条件的计算，不读取真值、不跳过任何局仪器请求。evaluator源码冻结一直启用。

审核从[report](report.md)、任务卡及[review.patch](review.patch)开始。独立[identity-check](identity-check.json)核对当前源码与包；[test-ledger](test-ledger.json)是唯一测试计数来源，试跑不叠加。所有已完成job/episode不可原地覆盖；新验证另取输出名，先保存输入身份。

本批没有提交、推送、部署、调用付费模型或改远端服务；原工作树其他修改保持。剩余人工审核和未运行层见[remaining-work](remaining-work.md)。
''')
    write('remaining-work.md','''
# 独立剩余项

| 项目 | 当前状态与下一边界 |
| --- | --- |
| 用户审核 | 两项3.0待审；关注新结构、连续域、函数容差和反应器仪器升级 |
| 当前RTX与人工像素核读 | 未运行；酶促OmniGlass需Isaac，反应器四位小数表须真实分辨率核读和送达验证 |
| 真实agent双轨×L1–L4 | 未运行，无本轮新增付费授权；本地reference/oracle不代表模型读图或发现过程 |
| 外部候选Linux隔离 | Windows只验证不可用时infra_error，真实Landlock/seccomp执行另验 |
| 发布/共享GPU/服务 | 未运行、未占用或重配置；没有部署/重启 |
| 最后一项诊断 | fruit_amino_acid_diagnosis仍按2.0实际协议，未在本批强贴L4 |
| 全库旧测试/历史合同漂移 | 未声明全通过；前批共享hash漂移不能靠本批刷hash重标旧成绩 |

最终本批本地验证无待修失败；初稿失败保留，仪器分度和参考辨识已实际修正而非放宽结果门。L2/L4通过也不能核验agent是否主动排查异常，开发证书不构成候选取证要求。
''')
    frozen=read('diagnosis-fifth-review-v4-manifest.json');drift=[]
    for rel,h in frozen['files'].items():
        if rel.startswith('src/') and Path(rel).suffix in ('.py','.json') and hashlib.sha256((ROOT/rel).read_bytes()).hexdigest()!=h:drift.append(rel)
    relevant=[p for p in drift if not p.startswith('src/phybench/tasks/') or any(p.startswith('src/phybench/tasks/'+t+'/') for t in TASKS)];assert not relevant,relevant
    asset_drift=[]
    for t in TASKS:
        for p in (B/'before/assets'/t).rglob('*'):
            if p.is_file() and p.name not in ('README.md','audit-source-manifest.json'):
                rel=p.relative_to(B/'before')
                if not (ROOT/rel).exists() or p.read_bytes()!=(ROOT/rel).read_bytes():asset_drift.append(rel.as_posix())
    assert not asset_drift,asset_drift
    write('delivery-notes.json',json.dumps(dict(documentation_only_after_snapshot=['docs/README.md: removed trailing blank line','assets/coupled_assay_diagnosis/README.md: corrected evidence link','assets/reactor_mixing_diagnosis/README.md: corrected evidence link'],
        raw_delivery_check='delivery-source-check.json',scoped_interpretation='delivery-source-check-scope.json',
        unrelated_task_changes_not_part_of_batch=True),indent=2))
    write('identity-check.json',json.dumps(dict(source_snapshot=frozen['root'],all_source_python_json_match=not drift,task_and_shared_runtime_sources_match=True,source_drift=drift,original_exported_assets_unchanged=True,asset_drift=asset_drift),indent=2))
    if drift:
        with (B/'report.md').open('a',encoding='utf8') as f:f.write('\n其他任务在封存后另有变化：'+', '.join(drift)+'；本批两任务和共享运行时仍一致，最终验证未混入这些新版本。\n')
    scope=set()
    for t in TASKS:
        scope.update(p.relative_to(ROOT) for p in (ROOT/'src/phybench/tasks'/t).rglob('*') if p.is_file() and p.suffix in ('.py','.json','.md'))
        scope.update([Path('assets')/t/'README.md',Path('assets')/t/'audit-source-manifest.json',Path('docs/scientific-contracts')/(t+'.json')])
    scope.update(p.relative_to(B/'before') for p in (B/'before/tests').rglob('*.py'))
    scope.update([Path('tests/unit/test_diagnosis_fifth_two_result_only.py'),Path('tests/unit/test_diagnosis_fifth_two_entrypoints.py')])
    scope.update(p.relative_to(ROOT) for p in (ROOT/'tools/evaluation').glob('*diagnosis_fifth*.py'))
    patch=[];changed=[]
    for rel in sorted(scope):
        p=ROOT/rel;old=B/'before'/rel
        if not p.exists():continue
        a=old.read_text(encoding='utf-8-sig').splitlines(keepends=True) if old.exists() else [];c=p.read_text(encoding='utf-8-sig').splitlines(keepends=True)
        if a!=c:
            changed.append(rel.as_posix());patch.extend(difflib.unified_diff(a,c,fromfile='before/'+rel.as_posix() if old.exists() else '/dev/null',tofile='after/'+rel.as_posix()))
    write('review.patch',''.join(patch));write('changed-files.json',json.dumps(dict(scope_files=changed,shared_docs=['README.md','docs/README.md','docs/experiments.md','docs/diagnosis-audit.md','docs/architecture.md','docs/development.md'],shared_docs_patch_policy='current files linked separately; omit shared whole-file changes to avoid attributing unrelated preexisting work'),indent=2))
    files=[B/n for n in ('report.md','inventory.md','session-summary.md','remaining-work.md')]
    for t in TASKS:
        files.extend([ROOT/'src/phybench/tasks'/t/'README.md',ROOT/'src/phybench/tasks'/t/'configs/README.md',ROOT/'assets'/t/'README.md'])
    missing=[]
    for p in files:
        for target in re.findall(r'\]\(([^)]+)\)',p.read_text(encoding='utf8')):
            if '://' not in target and not target.startswith('#') and not (p.parent/target.split('#')[0]).exists():missing.append((str(p),target))
    assert not missing,missing
    write('link-check.json',json.dumps(dict(files=[str(p) for p in files],missing=missing),indent=2))
    evidence={p.relative_to(B).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(B.rglob('*')) if p.is_file() and p.name not in ('review-bundle.zip','evidence-manifest.json')}
    write('evidence-manifest.json',json.dumps(dict(algorithm='sha256',files=evidence),indent=2))
    with zipfile.ZipFile(B/'review-bundle.zip','w',zipfile.ZIP_DEFLATED) as archive:
        for name in ('report.md','inventory.md','session-summary.md','remaining-work.md','review.patch','changed-files.json','test-ledger.json','identity-check.json','evidence-manifest.json'):archive.write(B/name,name)
        for t in TASKS:archive.write(ROOT/'src/phybench/tasks'/t/'README.md','task-cards/'+t+'.md')
    print(json.dumps(dict(unique_tests=len(ids),main=len(matrix),independent=len(independent),science=len(science),guesses=sum(r['denominator'] for r in guess),changed_files=len(changed),evidence_files=len(evidence))))
if __name__=='__main__':main()
