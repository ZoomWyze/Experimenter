"""Generate only this batch's review navigation, diff and sealed evidence inventory."""
import difflib,hashlib,json,re,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
B=ROOT/'runs/experiment-audit-20261124-diagnosis-fourth-two'
TASKS=('calorimeter_fault_diagnosis','opamp_distortion_diagnosis')
def read(name):return json.loads((B/name).read_text(encoding='utf8'))
def write(name,value):(B/name).write_text(value.strip()+'\n',encoding='utf8')
def main():
    tests=read('tests-invocation.json');matrix=read('reference-matrix.json');independent=read('independent-matrix.json');science=read('science-matrix.json');guess=read('guessing.json')
    ids=sorted(set(tests['test_ids']));assert tests['exit_code']==0 and len(ids)==tests['tests_run']
    assert len(matrix)==320 and len(independent)==64 and len(science)==96
    assert all(r['success'] and r['valid'] and r['budget'] for r in matrix+independent)
    for job in ('tests','matrix','independent','science','guessing','assets','entrypoints','contracts'):
        assert read(job+'-command.json')['exit_code']==0,job
    assert all(r['exit_code']==0 for r in read('repository-checks/exit.json'))
    actual=sorted({(r['task'],r['level'],r['visual']) for r in read('tests-coverage.json') if r['task'] in TASKS});assert len(actual)==16
    write('test-ledger.json',json.dumps(dict(unique_count=len(ids),test_ids=ids,executions=tests['tests_run'],actual_task_level_track=actual,
        pilot_executions_not_added=True,subtests_and_seed_matrices_not_added=True),indent=2))
    scientific_rows=[]
    for task in TASKS:
        group=[r for r in science if r['task']==task]
        assert all(r['reference_success'] and r['baseline_minimax_error']>r['baseline_gate'] and r['corrected_domain_error']<=r['corrected_gate'] for r in group)
        scientific_rows.append(f"| {task} | {min(r['baseline_minimax_error'] for r in group):.9g} {group[0]['baseline_units']} | {group[0]['baseline_gate']} {group[0]['baseline_units']} | {max(r['corrected_domain_error'] for r in group):.9g} | {group[0]['corrected_gate']} |")
    guesses=[]
    for task in TASKS:
        for level in ('L1','L2','L3','L4'):
            group=[r for r in guess if r['task']==task and r['level']==level]
            guesses.append(f"| {task} | {level} | {next(r['successes'] for r in group if r['mode']=='textbook')}/200 | {next(r['successes'] for r in group if r['mode']=='random')}/200 |")
    write('report.md',f'''
# 第四批诊断实验：供审核

已完成 **量热系统故障诊断3.0**、**运算放大器故障诊断3.0** 的完整L1–L4与仅最终结果本地整改。{len(ids)}项唯一测试、320/320主参考、64/64独立seed参考、96/96科学证书通过；参考最多{max(r['calls'] for r in matrix+independent)}/100请求。状态为本地审核候选，当前RTX、人工像素核读、真实agent双轨与发布未运行。

审核入口：[量热任务卡](../../src/phybench/tasks/calorimeter_fault_diagnosis/README.md)、[运放任务卡](../../src/phybench/tasks/opamp_distortion_diagnosis/README.md)、[本批差异](review.patch)、[清单](inventory.md)、[会话总结](session-summary.md)、[剩余项](remaining-work.md)。

## 实际二维设计

| 任务 | L1 已知＋理想 | L2 已知＋真实 | L3 未知＋理想 | L4 未知＋真实 |
| --- | --- | --- | --- | --- |
| 量热 | 随机正常/探头迟滞/常数散热故障；共享C/H/tau基准 | 同seed同科学状态，每新温度事件8%概率±0.6..1.0 ℃错误 | Qloss=h0*x+h1*x²，h1=0.012..0.020 W/K²；常数散热族重拟合失败 | 同L3参数/样品/动力学，叠加同类显示错误 |
| 运放 | 随机正常/慢器件/反馈增益/供电故障；共享单极点、压摆和轨限制 | 同seed同物理波形，每新scope触发8%概率仅基波游标±0.04..0.08 V错误 | 反馈模块额外极点6000..10000 Hz；原单极点族失败 | 同L3系统，叠加同类局部游标错误 |

量热科学/显示流为[seed,83031]和[seed,event,583031]；运放为[seed,120231]和[seed,event,5120231]。L1/L3只有温度0.02 ℃、scope0.001 V等正常量化，没有额外噪声。异常固定在原采集事件，回看不重抽，新采集可恢复；8%不是每局配额。L1/L2和L3/L4同动作真值配对，四档公共题面、仪器、schema、100预算、结果域及容差相同。

旧2.0把已有参数偏移当L3，且强制取证、预测或指定维修路线。本批新增关系结构，实际模型加载result_only_v3.json，spec/model/robot_free/Studio/数值入口和runner均接入L4。没有新增中央按任务名的科学分派或修改其他实验的成功语义。

## 最终科学验收

| 条件 | 原始/终态来源与公开判据 |
| --- | --- |
| 量热diagnosis | 与原始none/probe/insulation/nonlinear_insulation一致 |
| 量热C、tau、固体比热 | 原始真值相对误差分别≤10%、15%、10% |
| heat_loss_coefficients=[h0,h1] | Qloss(x)=h0*x+h1*x² W，整个温差x=0..20 K最大绝对误差≤0.20 W |
| 量热实际终态 | tau在2..5 s，线性系数0.04..0.12 W/K，同域实际散热绝对值≤2.4 W；初始答案不因维修改变 |
| 运放fault及两供电轨 | 原始normal/slow_opamp/feedback/supply/frequency_dependent_feedback准确；每原始轨误差≤0.05 V |
| inverse_gain_squared_coefficients=[a0,a1,a2] | z=(f/10000 Hz)^2，gain=1/sqrt(a0+a1*z+a2*z²)，全域正且有限；整个100..45000 Hz最大相对增益误差≤3% |
| 运放实际终态 | 上电，g10.78..11.22、ft0.8..1.2 MHz、sr0.4..0.6 V/us，轨距±12 V≤0.05 V；全域增益距健康标称响应≤3% |
| 有效性/执行 | 必要有限JSON数、合法枚举/向量长度；可计算函数；首次格式有效接受后冻结；所有请求≤100 |
| 可选诊断 | measurements/reasoning/假设/预测/异常笔记不控制有效性或成功，错误或缺失均可接受 |

完整成功=提交有效∧预算合规∧适用最终科学条件全部正确。边界包含，结果误差比较允许1e-12算术余量。函数检查连续域端点、正性及内部极值，接受达到精度的等价表示和舍入，不要求唯一隐藏公式。必要字段格式或不可计算函数可重试；科学错误的有效答案冻结。超预算保留可判断的科学布尔。evidence_sufficient=null/not_assessed，兼容score只为0/1。

取消最低浴采样窗口、质量/曲线覆盖、报告匹配、异常复测、成组游标、诊断/预测锁定、预留验证频率、图片送达和验证采集门。量热固体可在新鲜环境水中直接加入；运放断电后可直接更换模块。start_validation只是可选的维修资源锁定。无需自报修好、指定替换标签或先声明诊断；实际终态必须健康。零采集正确答案也可通过。L2/L4成功不证明agent执行过异常排查。

## 科学设计证书与容差边界

两实验各L3/L4×24个seed（0..19、71/137/503/917），共96条开发证书。量热用相同初态、50 g水、300 s，跨7个功率各9次采集；任意共享C/H/tau即使重新估参，固定时间探头响应仍是功率的仿射函数。LP允许任意截距/斜率，不限制原参数抽样范围，最佳重拟合仍失败。修正温度/探头动力学另与独立solve_ivp核对，最大误差约2e-9 ℃。20 W可以在60 ℃安全范围内达到最终x=0..20域。

运放先用实测轨电压和独立大信号斜率约束：任何匹配全部观察的基准模型，在小信号组都不能削顶或触发压摆。随后对1/gain²=a+b*(f/10000)^2做全局区间LP，a/b不限制原抽样范围；允许自由符号是对基准族的扩大。按输出电压区间求最小最大误差；开发端精确输入排除横轴量化争议，固定输入校准比例也可吸收到a/b。证书记录轨/斜率边界和全部独立事件。

| 实验 | 基准族最小最佳残差 | 正常半分度排除界 | 修正函数最大误差 | 结果门 |
| --- | --- | --- | --- | --- |
{chr(10).join(scientific_rows)}

**基准拟合残差、正常显示精度、函数答案误差及真实维修性能是不同指标。**量热0.20 W为20 W加热器满量程的1%，实际修正误差没有用完余量；终态2.4 W来自健康H上限×20 K。运放3%是连续域响应精度，不是游标0.5 mV残差；正常输入/输出量化传播和校准误差由多条件矩阵检验。L3/L4使用同一结果门，未为L4放宽或为通过率调门。这里不声称所有不同机制的近似函数都必然失败；达到公开精度的科学等价函数应接受，原始故障分类仍单独验收。

开发异常标记只用于隔离证书中的正常显示；参考策略只读受扰量化显示，未用隐藏参数或异常ID求解。修正答案在整个公开连续域验收，包含没有采集的新条件。证书是开发设计验证，不是参评agent的最低重复/报告门，也不证明其发现过程。原始[science-matrix.json](science-matrix.json)、[science-command](science-command.json)。

## 验证结果与实际覆盖

| 检查层 | 本批结果 | 原始证据 |
| --- | --- | --- |
| 唯一unittest | {len(ids)}/{len(ids)}，完整TestCase.id去重，不累加试跑或subTest | [tests.log](tests.log)、[test-ledger](test-ledger.json) |
| 构造覆盖 | 两任务×四档×两轨共16组合实际记录 | [tests-coverage](tests-coverage.json) |
| 主参考 | 320/320，20seed×2任务×4档×2接口 | [reference-matrix](reference-matrix.json) |
| 独立seed参考 | 64/64，71/137/503/917 | [independent-matrix](independent-matrix.json) |
| L4单独运行 | 主80/80＋独立16/16 | 上述矩阵按level过滤；不是L2+L3拼接 |
| 替代策略 | 量热不同质量/加热冷却时间/固体采样；运放不同频率/幅值/11次采集，四档通过 | 主测试中的alternative_valid_conditions |
| 实际L4 runner | 两任务通过，保存结果/轨迹/看板 | [entrypoint-runs](entrypoint-runs/invocation.json) |
| Studio与数值入口 | 离线四档构造、合同相同、工具隔离、视觉隐藏数字 | 主回归和覆盖账本 |
| ps1→sh包装 | 实际L4绑定和转发stub通过，无WSL/网络/模型调用 | entrypoint回归 |
| 显示与资产 | 两场景本地USD/纹理依赖及四档事件映射通过 | [asset-audit](asset-audit.json) |
| 注册/插件/仓库 | 三项exit=0，对当前工作树执行 | [repository-checks](repository-checks/exit.json) |
| 合同冻结 | 两任务当前3.0、四档、结果语义和源码hash通过 | [contracts-command](contracts-command.json)、[live-contract-command](live-contract-command.json) |
| RTX/人工读图/真实agent/发布 | 未运行 | [remaining-work](remaining-work.md) |

参考384局均有效、预算合规，实验矩阵infra_error=0。Windows外部候选隔离不可用测试验证的是明确infra_error返回，不是Linux候选实际运行。视觉接口使用特权显示oracle，没有像素识读。CPU OpenUSD未解析量热场景的Isaac内置OmniGlass.mdl；运放没有未解析依赖。

保留原USD和纹理，未重建或重标历史RTX。运放显示映射修正了一个回放问题：scope频率/时基取采集事件，generator显示当前设置；调整源频率后回看旧波形不再错误换时基，独立回归验证此行为。

## 猜测基线

每格200seed、课本与随机两策略，共3200条有效提交；不采集、不维修，配对档使用相同独立猜测。所有恰好正确答案都接受。原始[guessing.json](guessing.json)。

| 任务 | 档位 | 课本 / 200 | 随机 / 200 |
| --- | --- | --- | --- |
{chr(10).join(guesses)}

运放L1/L2课本通过44/200（22%），来自正常分支与健康标称值/容差；这是仅结果协议允许的猜中风险，明确供审核，不恢复过程门压低。未据这些基线推断真实agent难度区分度。

## 运行身份与失败保留

最终科学源码为`.runtime/diagnosis-fourth-review-v4`，[manifest](diagnosis-fourth-review-v4-manifest.json)与[identity-check](identity-check.json)可核对；所有最终实验检查导入同一包，未绕开evaluator源码冻结。前两次试跑的完整副本及输出保留，不合并为当前通过计数。早期快照和pilots内材料保留各自身份。

最终并行检查曾出现OpenUSD bad allocation、SciPy DLL分页文件不足和MemoryError；相关失败命令/日志存于[pilots](pilots/)。降低本地BLAS/OpenMP线程并减少并行后，仅重跑失败检查，全部通过；没有改变科学模型、容差或服务配置。最终命令的cwd、解释器、线程限制、退出码均在各*-command.json中实际记录。

当前注册50项、47项声明四档；诊断11项中8项迁移为四档/仅结果，剩3项保持原协议。[registry](registry.json)、[inventory](inventory.md)、[session-summary](session-summary.md)、[remaining-work](remaining-work.md)。前批历史证据不被本批finalize覆盖。
''')
    write('inventory.md','''
# 本批输入与逐项清单

范围为继续量热系统与运算放大器两项，不新增实验。原始cwd、git状态、授权边界见[input.json](input.json)，改前源码/资产/合同/索引在[before](before/)。原工作树已有大量未提交内容，本批不使用HEAD差异代替实际before→after。

| 任务 | 原身份 | 当前身份 | 状态 |
| --- | --- | --- | --- |
| calorimeter_fault_diagnosis | 2.0，scientific-outcome-v1，L1–L3、固定取证门 | 3.0，scientific-result-only-v1、law-observation-2x2-v1，L1–L4 | 本地审核候选 |
| opamp_distortion_diagnosis | 2.0，旧诊断/预测锁定及取证门，L1–L3 | 同为3.0新协议与四档 | 本地审核候选 |

| 路径 | 处理与边界 |
| --- | --- |
| 两任务spec/config/model/robot_free/contract/evaluator/studio/reference | 当前3.0入口；显式加载result_only_v3.json，不按最大文件名选配置 |
| configs其余JSON、旧evidence模块 | 原内容/路径作为历史保留，当前成功链不调用 |
| 两轨starter | 同步仅最终结果、工具help和真实终态要求，无旧证据声明 |
| 运放assets.py | scope回放频率改取原事件；未重建USD或纹理 |
| 两资产README/关联manifest | 关联3.0源码，几何/纹理/导出快照原字节保留，不表示RTX通过 |
| 专用与混合测试 | 原件备份before/tests；只迁移本批科学语义及必要动态档位选择，未声明全库旧测试通过 |
| scientific-contracts两任务JSON | 当前最终条件、schema、源码hash；原件保存在before/docs |
| 当前根/实验/诊断/架构/开发索引 | 50任务、47四档、8/11诊断迁移；不改变其余任务科学协议 |
| 前三批runs | 保留历史身份，不执行其finalize、不重标旧成绩 |

完整注册版本/档位见[registry.json](registry.json)，本批差异见[review.patch](review.patch)。唯一当前科学开发入口为两任务卡；详细证据与未运行层分见[report](report.md)及[remaining-work](remaining-work.md)。
''')
    write('session-summary.md',f'''
# 本次完成与续做入口

本批两项均完成3.0、完整四档和仅最终科学结果合同；{len(ids)}项唯一回归、384参考、96开发科学证书、3200猜测答案分别统计。四档参考请求上限77/100。当前注册、插件和仓库检查通过。

最终包`.runtime/diagnosis-fourth-review-v4`，Python为`.runtime/audit-remediation312/python.exe`（3.12.10）。每项真实命令及运行环境见*-command.json，测试ID与实际构造覆盖见[test-ledger](test-ledger.json)。本批线程限制仅影响本地验证进程；没有GPU、远端服务或付费模型调用。

运行入口为tools/evaluation/run_diagnosis_fourth_review.py与独立snapshot脚本。已完成job不可原地覆盖；重验请用新输出名称，尤其不要覆盖已完成episode。失败尝试按pilots保留，不叠加到唯一测试数。

用户审核从[report.md](report.md)、两任务卡和[review.patch](review.patch)开始。工作树已有改动保持，未提交/推送/部署。没有把参考策略或显示oracle称为真实agent成绩；剩余层见[remaining-work](remaining-work.md)。
''')
    write('remaining-work.md','''
# 独立剩余项

| 项目 | 状态与下一边界 |
| --- | --- |
| 人工审核两项3.0 | 待用户审核未知关系、函数域/精度、实际维修标准和运放22%课本猜测率 |
| 当前RTX与人工像素核读 | 未运行；量热OmniGlass须Isaac环境；运放频率回放映射需当前版本画面复核 |
| 真实agent数值/视觉×L1–L4 | 全部未运行，无本轮新增付费评测授权；oracle不识别像素 |
| 外部候选Linux隔离 | Windows只测试不可用时infra_error路径；真实Landlock/seccomp执行另验 |
| 发布、共享GPU、服务 | 未运行、未占用或改配置；没有模型/服务重启 |
| 其余三项诊断 | fruit_amino_acid_diagnosis、coupled_assay_diagnosis、reactor_mixing_diagnosis尚未迁移，保持各自实际协议 |
| 全库历史测试/合同漂移 | 未声明全通过；只计本批记录的影响范围。前批共享hash历史漂移不以本批刷新重标成绩 |

本批最终本地检查无待修失败。保留内存不足的失败尝试及后续同源码重跑结果，不将其写成科学失败。L3/L4证书不构成agent最低取证门，成功也不证明其实际执行发现或排查过程。
''')
    frozen=read('diagnosis-fourth-review-v4-manifest.json');drift=[]
    for rel,h in frozen['files'].items():
        if rel.startswith('src/') and Path(rel).suffix in ('.py','.json') and hashlib.sha256((ROOT/rel).read_bytes()).hexdigest()!=h:drift.append(rel)
    relevant=[p for p in drift if not p.startswith('src/phybench/tasks/') or any(p.startswith('src/phybench/tasks/'+t+'/') for t in TASKS)]
    assert not relevant,relevant
    asset_drift=[]
    for task in TASKS:
        for p in (B/'before/assets'/task).rglob('*'):
            if p.is_file() and p.name not in ('README.md','audit-source-manifest.json'):
                rel=p.relative_to(B/'before')
                if not (ROOT/rel).exists() or p.read_bytes()!=(ROOT/rel).read_bytes():asset_drift.append(rel.as_posix())
    assert not asset_drift,asset_drift
    write('identity-check.json',json.dumps(dict(source_snapshot=frozen['root'],all_source_python_json_match=not drift,
        task_and_shared_runtime_sources_match=True,source_drift=drift,original_exported_asset_bytes_unchanged=True,asset_drift=asset_drift),indent=2))
    if drift:
        with (B/'report.md').open('a',encoding='utf8') as f:f.write('\n其他任务在封存后另有改动：'+', '.join(drift)+'；本批源码和共享运行时仍一致，最终验证没有混用这些新版本。\n')
    scope=set()
    for t in TASKS:
        scope.update(p.relative_to(ROOT) for p in (ROOT/'src/phybench/tasks'/t).rglob('*') if p.is_file() and p.suffix in ('.py','.json','.md'))
        scope.update([Path('assets')/t/'README.md',Path('assets')/t/'audit-source-manifest.json',Path('docs/scientific-contracts')/(t+'.json')])
    scope.update(p.relative_to(B/'before') for p in (B/'before/tests').rglob('*.py'))
    scope.update([Path('tests/unit/test_diagnosis_fourth_two_result_only.py'),Path('tests/unit/test_diagnosis_fourth_two_entrypoints.py'),Path('tests/unit/diagnosis_fourth_cases.py')])
    scope.update(p.relative_to(ROOT) for p in (ROOT/'tools/evaluation').glob('*diagnosis_fourth*.py'))
    patch=[];changed=[]
    for rel in sorted(scope):
        p=ROOT/rel;old=B/'before'/rel
        if not p.exists():continue
        a=old.read_text(encoding='utf-8-sig').splitlines(keepends=True) if old.exists() else []
        c=p.read_text(encoding='utf-8-sig').splitlines(keepends=True)
        if a!=c:
            changed.append(rel.as_posix());patch.extend(difflib.unified_diff(a,c,fromfile='before/'+rel.as_posix() if old.exists() else '/dev/null',tofile='after/'+rel.as_posix()))
    write('review.patch',''.join(patch));write('changed-files.json',json.dumps(dict(scope_files=changed,
        shared_docs=['README.md','docs/README.md','docs/experiments.md','docs/diagnosis-audit.md','docs/architecture.md','docs/development.md'],
        shared_docs_patch_policy='current files linked separately; omit shared whole-file changes to avoid attributing unrelated existing work'),indent=2))
    files=[B/n for n in ('report.md','inventory.md','session-summary.md','remaining-work.md')]+[ROOT/'src/phybench/tasks'/t/'README.md' for t in TASKS]
    missing=[]
    for p in files:
        for target in re.findall(r'\]\(([^)]+)\)',p.read_text(encoding='utf8')):
            if '://' not in target and not target.startswith('#') and not (p.parent/target.split('#')[0]).exists():missing.append((str(p),target))
    assert not missing,missing
    write('link-check.json',json.dumps(dict(files=[str(p) for p in files],missing=missing),indent=2))
    evidence={p.relative_to(B).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(B.rglob('*')) if p.is_file() and p.name not in ('review-bundle.zip','evidence-manifest.json')}
    write('evidence-manifest.json',json.dumps(dict(algorithm='sha256',files=evidence),indent=2))
    with zipfile.ZipFile(B/'review-bundle.zip','w',zipfile.ZIP_DEFLATED) as z:
        for n in ('report.md','inventory.md','session-summary.md','remaining-work.md','review.patch','changed-files.json','test-ledger.json','identity-check.json','evidence-manifest.json'):z.write(B/n,n)
        for t in TASKS:z.write(ROOT/'src/phybench/tasks'/t/'README.md','task-cards/'+t+'.md')
    print(json.dumps(dict(unique_tests=len(ids),main=len(matrix),independent=len(independent),science=len(science),guesses=sum(r['denominator'] for r in guess),changed_files=len(changed),evidence_files=len(evidence))))
if __name__=='__main__':main()
