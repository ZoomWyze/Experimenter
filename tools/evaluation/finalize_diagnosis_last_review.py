"""Package only the final immutable run; preserve every earlier attempt."""
import difflib,hashlib,json,re,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
B=ROOT/'runs/experiment-audit-20261124-diagnosis-last-one'
F=B/'final-v2'
TASK='fruit_amino_acid_diagnosis'
def read(p):return json.loads(p.read_text(encoding='utf8'))
def write(name,s):(B/name).write_text(s.strip()+'\n',encoding='utf8')
def main():
    tests=read(F/'tests-invocation.json');matrix=read(F/'reference-matrix.json');independent=read(F/'independent-matrix.json');science=read(F/'science-matrix.json');guesses=read(F/'guessing.json')
    for name in ('tests','matrix','independent','science','assets','entrypoints','contracts','guessing'):assert read(F/(name+'-command.json'))['exit_code']==0,name
    ids=sorted(set(tests['test_ids']));assert tests['exit_code']==0 and len(ids)==tests['tests_run'] and not tests['skips']
    assert len(matrix)==160 and len(independent)==32 and len(science)==48
    assert all(r['success'] and r['scientific'] and r['valid'] and r['budget'] and r['infra_error'] is None for r in matrix+independent)
    assert all(r['reference_success'] and r['baseline_minimax_error']>r['baseline_gate'] and r['corrected_domain_error']<=r['corrected_gate'] and r['corrected_normal_prediction_error']<=.5+1e-8 for r in science)
    baseline=min(r['baseline_minimax_error'] for r in science)
    max_error=max(r['errors']['matrix_relative'] for r in matrix+independent)
    assert sum(r['denominator'] for r in guesses)==1600
    assert all(r['exit_code']==0 for r in read(B/'repository-checks/exit.json'))
    assert all(r['exit_code']==0 for r in read(B/'delivery-checks.json'))
    assert read(B/'registry.json')['counts']==dict(total=50,four_levels=50,diagnosis=11,diagnosis_migrated=11)
    actual=sorted({(r['task'],r['level'],r['visual']) for r in read(F/'tests-coverage.json') if r['task']==TASK});assert len(actual)==8
    entries=read(F/'entrypoint-runs/invocation.json')['rows'];assert len(entries)==1 and entries[0]['passed'] and entries[0]['valid'] and entries[0]['level']=='L4'
    write('test-ledger.json',json.dumps(dict(unique_count=len(ids),test_ids=ids,executions=tests['tests_run'],actual_task_level_track=actual,subtests_and_seed_matrices_not_added=True,pilots_not_added=True),indent=2))
    frozen=read(F/'diagnosis-last-review-v2-manifest.json');drift=[]
    for name,h in frozen['files'].items():
        if name.startswith('src/') and Path(name).suffix in ('.py','.json') and hashlib.sha256((ROOT/name).read_bytes()).hexdigest()!=h:drift.append(name)
    relevant=[n for n in drift if not n.startswith('src/phybench/tasks/') or n.startswith('src/phybench/tasks/'+TASK+'/')];assert not relevant,relevant
    asset_drift=[]
    for p in (B/'before/assets'/TASK).rglob('*'):
        if p.is_file() and p.name not in ('README.md','audit-source-manifest.json'):
            name=p.relative_to(B/'before')
            if not (ROOT/name).exists() or p.read_bytes()!=(ROOT/name).read_bytes():asset_drift.append(str(name))
    assert not asset_drift,asset_drift
    association=read(ROOT/'assets'/TASK/'audit-source-manifest.json')
    for section in ('source','assets'):
        assert all(hashlib.sha256((ROOT/n).read_bytes()).hexdigest()==h for n,h in association[section].items())
    write('identity-check.json',json.dumps(dict(source_snapshot=frozen['root'],task_and_shared_sources_match=True,all_source_python_json_match=not drift,unrelated_source_drift=drift,original_exported_assets_unchanged=True,source_asset_association_match=True),indent=2))
    max_error=max(r['errors']['matrix_relative'] for r in matrix+independent)
    max_calls=max(r['calls'] for r in matrix+independent)
    baseline=min(r['baseline_minimax_error'] for r in science)
    guess_rows='\n'.join('| '+r['level']+' | '+r['mode']+' | '+str(r['successes'])+'/200 |' for r in guesses)
    variants=[]
    for level in ('L1','L2','L3','L4'):
        group=[r for r in matrix if r['level']==level]
        for family in sorted({r['family'] for r in group}):
            g=[r for r in group if r['family']==family];variants.append(f"| {level} | {family} | {sum(r['success'] for r in g)}/{len(g)} |")
    write('report.md',f"""
# 诊断类第六批收尾：供审核

按用户确认，本批只改最后一项 **水果游离氨基酸样品前处理故障诊断与回收验证**，升级3.0，完整L1–L4二维分级与仅最终科学结果验收。当前注册的11项诊断均已迁移为本地审核候选，50项实验均声明四档；这不代表真实RTX、真实agent或正式发布已验收。

最终源码为`.runtime/diagnosis-last-review-v2`。本批 **{len(ids)}/{len(ids)}项唯一测试、160/160主参考、32/32独立seed、48/48科学证书通过**；最多{max_calls}/100请求，基质函数全域最大相对误差{max_error:.4%}，结果门8%。只统计[final-v2](final-v2/)中的最终运行，根目录的v1失败与初步smoke保留原身份。

审核从[当前任务卡](../../src/phybench/tasks/fruit_amino_acid_diagnosis/README.md)、[本批差异](review.patch)开始。输入/原件见[inventory](inventory.md)、[input](input.json)、[before](before/)，未验层见[remaining-work](remaining-work.md)，续做见[session-summary](session-summary.md)。

## 二维设计与真实科学对象

| 规律轴 | 理想状态 | 真实状态 |
| --- | --- | --- |
| 已知规律 | L1：随机健康或萃取损失/柱保留/色素穿透故障，F(p)=1/(1+beta*p) | L2：同seed同科学系统，新增稀疏峰显示错误 |
| 未知规律 | L3：F(p)=1/(1+beta*p+gamma*p²)，原共享beta族失效 | L4：同seed同L3科学系统，叠加同类错误 |

原2.0的L3只改变eta/r/色素穿透参数，仍可用旧结构解释；本次把这些常规故障纳入L1/L2。L3/L4增加浓度曲率gamma25..45(mL/pigment)²，色素穿透0.65..0.85，eta/r健康；beta4..6mL/pigment。已知格原参数范围及单故障分布见任务卡。该响应是有限域教学有效模型，不宣称真实氨基酸检测的通用物理定律。

科学流[seed,70031]、观测流[seed,event,570031]独立。L1/L2和L3/L4同动作下真实native、spike、色素、体积轨迹相同。每个新峰12%概率加正负1800..3000area，只改变该次显示，再以1area量化；原显示固定，新采集可正常。质量0.01g、体积0.1mL、颜色0.001AU；理想档没有额外高斯噪声。不是每局固定第一个错误，也不按难度改变参数容差或公共提示。

新增公开dilute_sample，实际加入0.1..20mL溶剂，总液体≤30mL，保持native/spike/色素数量。四档同用该控制、题面、schema、预算和结果域。加标/分取/提取/洗脱仍真实守恒，不凭记录模拟库存。旧USD/贴图原字节保持，显示继续采用现有分度；本轮没有仪器分度升级。

## 最终结果合同与删除的旧门

| 必要科学结果 | 当前判据 |
| --- | --- |
| 原始diagnosis | baseline/extraction_loss/unwanted_retention/matrix_suppression/nonlinear_matrix_response准确 |
| native_umol_per_g | 原始native含量相对误差≤5% |
| extraction_fraction、retention_fraction | 原始shake eta和pH4.5 r绝对误差各≤0.04 |
| matrix_response_coefficients=[a,b,c] | F(p)=1/(a+b*p+c*p²)，p=0..0.20pigment/mL；系数单位1、mL/pigment、(mL/pigment)²；全域最大相对误差≤8% |
| 实际选定样品 | 当前流穿液无添加spike，native≥其水果root初始native的90%，实际F≥0.94 |
| recovered_umol | 所选样品当前native量，误差≤max(2umol,实际量3%) |

完整成功=提交有效∧预算合规∧全部适用最终科学结果正确。必要有限JSON数、合法ID/分类/向量和全域正且有限的分母属于有效性；首个有效提交冻结，错误科学答案也冻结；无效提交可重试。100请求包含失败、help和submit；超预算保留独立科学判断。端点、分母极值与比值导数根检查整个函数域，不要求唯一系数，合格舍入/科学等价表示可通过；边界包含、1e-12算术余量。

函数8%属于全域响应容许量；实际选定样品另以回收90%、F0.94和native量3%验收，不能用函数余量替代产品精度。颜色半分度0.0005AU在公开参数和p≤0.20下，局部响应误差传播约≤0.38%；峰半分度0.5area。联合估参的全域最坏误差未作理论保证，另由多seed、不同质量/稀释序列和pH验证可达性，未按通过率倒推或放宽门限。

删除旧evidence_sufficient、reading_evidence、显示匹配/图像送达、空白/标准/预加标配对、同根组分和依赖链、最低采集/复测、定量历史残差、start_validation后新鲜样品及仅改故障轴等成功门。start_validation只留可选阶段笔记，不限制操作。任何有效路线只要实际产品和科学答案合格均可通过，包括健康分支额外使用超声/低pH/高容量柱。measurements/reasoning、假设/预测/异常说明、证据ID可缺失、错格式或虚构，不影响结果。

正确答案无需任何峰/颜色采集，也不必提交测量表；产品目标仍要求真实制备，不能用自报健康或一个正确样品的数字替代选定的不合格样品。passed/outcome.success/complete_task_success一致，evidence_sufficient=null/not_assessed，score仅0/1，权重和旧过程硬门为空。原始诊断始终对初始模型判定，不被后续制备改变。

## 未知关系的全基准族排除

对L3/L4各24个开发seed（0..19、71/137/503/917），共48份证书。保持同一提取液native/色素数量，独立采峰覆盖5/7/10/15/20mL，另做20umol标准加入后的20.5mL条件。

对于任意共享正beta的旧基准，峰扣空白后Y=800*(A+spike)/(V+B)，A为未知初始native量，B=beta*G为未知非负常数。证书允许A/B在全部非负空间重估，不局限旧抽样范围；这包含整个旧物理模型族。固定峰误差delta时，(Y−delta)*(V+B)≤800*(A+spike)≤(Y+delta)*(V+B)构成线性不等式，使用全局LP可行性与二分求最佳最大误差。不是一次标称预测失配，也没有为每条观测另取参数。

48份证书中，旧族最佳残差最小值 **{baseline:.6f}area**，仍远高于正常半分度 **0.5area**；修正动力学对正常显示在半分度内，公共显示推断的最终函数在整个p域达到8%。开发端只用异常标记隔离证书的正常观测，参考策略绝不读seed/隐藏参数/异常标记。全域函数检查包含未采条件；跨条件证书与参考不同稀释序列分开。证书是开发设计验收，不转成参评agent的取证门。

[science-matrix](final-v2/science-matrix.json)、[science-command](final-v2/science-command.json)保留原始显示、包络、修正误差和实际调用次数。

## 本地验证范围

| 层 | 结果与证据 |
| --- | --- |
| 唯一unittest | {len(ids)}/{len(ids)}，无skip；完整TestCase.id去重见[test-ledger](test-ledger.json)、[tests-invocation](final-v2/tests-invocation.json) |
| 实际档位/接口构造 | 1任务×4档×两接口共8组合，见[tests-coverage](final-v2/tests-coverage.json) |
| 主参考 | 160/160，seed0..19×四档×数值/特权显示oracle；[reference-matrix](final-v2/reference-matrix.json) |
| 独立开发seed | 32/32，71/137/503/917；[independent-matrix](final-v2/independent-matrix.json) |
| 单独L4组合 | 主40/40＋独立8/8，不能用L2/L3拼接 |
| 替代策略 | 质量1.2g、稀释5/7/11/19mL、pH2.2，四档通过；不要求唯一参考路线 |
| 科学证书 | 48/48，全基准族排除、正常量化和最终全域函数检查独立留证 |
| 实际runner/Studio/包装器 | L4真实保存结果、轨迹和dashboard；四档Studio离线构造、ps1参数绑定/转发stub；[entrypoint-runs](final-v2/entrypoint-runs/invocation.json) |
| 资产/显示 | CPU USD依赖检查、四档当前峰/颜色/稀释体积到表格映射通过；[asset-audit](final-v2/asset-audit.json) |
| 仓库/合同 | task-check/plugin-check/repo-check均exit0；当前工作树科学合同与范围内diff检查通过；[repository-checks](repository-checks/exit.json)、[delivery-checks](delivery-checks.json) |
| 当前RTX/人工像素/真实agent/发布 | 未运行；CPU映射和显示oracle不代表像素识读 |

主/独立192次均有效、预算合规、infra_error=0；全域基质函数最大相对误差为{max_error:.6%}。Windows隔离回归只确认隔离不可用时infra_error且不导入候选；不是Linux候选真实执行通过。没有模型请求、远端GPU、服务重启或部署。单元测试里的seed子例、实际runner、试跑和重复矩阵不叠加到唯一测试数。

主矩阵各变体实际覆盖：

| 档位 | 原始变体 | 成功/执行 |
| --- | --- | --- |
{chr(10).join(variants)}

## 零采集猜测基线

每格200个seed，两种策略共1600条有效提交，均先用同一通用路线制备实际产品，再盲报结果；不做峰/颜色采集。随机答案在配对档共享，碰巧正确的标称答案正常接受，不以缺证据拒绝。原始[guessing](final-v2/guessing.json)。

| 档位 | 策略 | 成功/200 |
| --- | --- | --- |
{guess_rows}

该基线测最终接受集合，不能据此推断真实agent区分度或是否执行了异常排查。

## 失败、身份和审核边界

初步smoke的3个seed通过，但review-v1主矩阵只有148/160；固定三次中位数在连续离群值下污染残渣/保留/终样定量，另有异常暴露测试seed和任务卡版本标记错误。全部原结果保留在根目录及`.runtime/diagnosis-last-review-v1`。最终参考改为从显示数据识别一致的量化读数簇，缺少一致值时自适应补采；没有读取异常标签，也没有更改科学系统、干扰比例、容差或预算。该策略是开发可行例，未变成agent采集次数门。

当前最终源码`.runtime/diagnosis-last-review-v2`，[manifest](final-v2/diagnosis-last-review-v2-manifest.json)、[identity-check](identity-check.json)确认本任务/共享运行时与验证一致、原导出资产未变。没有禁用evaluator源码冻结。每项测试/矩阵/证书/资产/入口命令在final-v2/*-command.json及对应invocation中实际记录，完成job不原地覆盖。其他任务的同期变化单列于身份检查，不归入本批差异或验证。

仅声明本批本地审核候选完成；当前RTX、人工核读、真实agent双轨和发布仍待独立验收。用户明确本批只改最后一项，未新增第二项实验。全部11项诊断现行入口见[诊断索引](../../docs/diagnosis-audit.md)，前五批报告和成绩不覆盖。
""")
    write('inventory.md',"""
# 本批输入与逐项清单

用户原请求继续两个；核对11项注册诊断后，仅fruit_amino_acid_diagnosis尚未迁移。用户明确选择本批只改最后一项。原cwd、工作树、授权边界见[input](input.json)，开始前原件见[before](before/)。

| 对象 | 改前 | 当前与处理 |
| --- | --- | --- |
| 水果氨基酸诊断 | 2.0、三档、scientific-outcome-v1、证据门 | 3.0、完整四档、scientific-result-only-v1、law-observation-2x2-v1 |
| model/config/spec | L3为旧参数故障，L2固定首峰偏移/高斯噪声 | 已知格随机常规故障，未知格新响应曲率；独立稀疏事件错误 |
| robot_free/contract/evaluator/studio | 指定配对、时序、证据和单轴修复 | 直接最终结果，真实产品与原始科学答案分开；可选笔记不评分 |
| 稀释控制 | 无 | 实际加入溶剂，物料守恒、公共分度和资源限额 |
| reference/starters/tests | 旧证据流程 | 公共显示一致性推断、结果合同；旧专用测试原件保留 |
| 资产 | 既有USD/纹理与titration依赖 | 原字节不变，当前关联/说明更新，CPU显示映射另验 |
| scientific-contract | 旧2.0合同 | before保留，当前3.0语义与依赖hash，v1中间件另存 |
| configs/l1,l2,l3 | 旧冻结配置 | 原内容保留，当前不加载；README注明历史 |
| 当前索引 | 10/11诊断迁移、49/50四档 | 11/11诊断迁移、50/50四档；每任务验证层仍各自独立 |
| 历史批次与其他改动 | 大量已存在未提交工作 | 不覆盖旧批次、不归属为本批、不重标成绩 |

[registry](registry.json)、[changed-files](changed-files.json)、[review.patch](review.patch)供逐文件核查。共享索引全文含其他工作，其diff不纳入本批整文件补丁，避免误归属。
""")
    write('session-summary.md',f"""
# 本次完成与续做身份

用户确认仅收尾最后一项诊断。fruit_amino_acid_diagnosis现为3.0、完整二维四档与仅结果，本地{len(ids)}项唯一测试、192次参考、48科学证书、1600猜测分别统计。当前所有11项诊断均已迁移为本地候选。

最终源码`.runtime/diagnosis-last-review-v2`，Python`.runtime/audit-remediation312/python.exe`；所有最终任务记录在[final-v2](final-v2/)，精确命令见*-command.json和*-invocation.json。根目录smoke、review-v1及失败日志保留，不能与v2统计混合。新验证另命名，不覆盖完成job/episode，不删除快照内部文件或禁用evaluator冻结。

审核从[report](report.md)、任务卡和[review.patch](review.patch)开始；[test-ledger](test-ledger.json)按完整TestCase.id去重，[identity-check](identity-check.json)核对科学来源，[remaining-work](remaining-work.md)单列未验层。没有提交、推送、远端部署、付费模型或共享服务操作。
""")
    write('remaining-work.md',"""
# 独立剩余项

| 项目 | 状态与后续边界 |
| --- | --- |
| 用户审核 | 本任务3.0待审，关注新响应曲率、定量答案和真实样品合同 |
| 当前RTX/人工像素核读 | 未运行；CPU USD与表格映射不是像素可读性，OmniGlass需Isaac解析 |
| 真实agent两轨×L1–L4 | 未运行，无本轮新增付费授权；参考/oracle不代表模型读图或发现过程 |
| 真实Linux候选隔离 | Windows仅验证不可用时infra_error；Landlock/seccomp实际执行另验 |
| 发布与远端共享GPU/服务 | 未运行，未占用或重启/重配 |
| 其余诊断 | 已迁移10项保持前五批身份；本批不重验其RTX或刷新旧合同/成绩 |
| 全库测试 | 未声明全库unittest通过；本批定向/共享消费者及仓库入口通过 |

本批最终本地验证无待修失败，v1失败保留。诊断类11/11迁移完成仅指本地实现/审核候选，所有实验的真实视觉/模型验收仍以各自证据为准。
""")
    scope=set(p.relative_to(ROOT) for p in (ROOT/'src/phybench/tasks'/TASK).rglob('*') if p.is_file() and p.suffix in ('.py','.json','.md'))
    scope.update([Path('assets')/TASK/'README.md',Path('assets')/TASK/'audit-source-manifest.json',Path('docs/scientific-contracts')/(TASK+'.json'),Path('tests/unit/test_fruit_amino_acid_diagnosis.py'),Path('tests/unit/test_diagnosis_last_result_only.py'),Path('tests/unit/test_diagnosis_last_entrypoints.py')])
    scope.update(p.relative_to(ROOT) for p in (ROOT/'tools/evaluation').glob('*diagnosis_last*.py'))
    changed=[];patch=[]
    for rel in sorted(scope):
        p=ROOT/rel;old=B/'before'/rel
        a=old.read_text(encoding='utf-8-sig').splitlines(keepends=True) if old.exists() else [];c=p.read_text(encoding='utf-8-sig').splitlines(keepends=True)
        if a!=c:
            changed.append(str(rel));patch.extend(difflib.unified_diff(a,c,fromfile='before/'+rel.as_posix() if old.exists() else '/dev/null',tofile='after/'+rel.as_posix()))
    write('review.patch',''.join(patch));write('changed-files.json',json.dumps(dict(scope_files=changed,shared_docs=['docs/README.md','docs/experiments.md','docs/diagnosis-audit.md','docs/architecture.md','docs/development.md'],shared_docs_patch_policy='omit unrelated full-file edits; preserve originals before and use current links'),indent=2))
    docs=[B/n for n in ('report.md','inventory.md','session-summary.md','remaining-work.md')]+[ROOT/'src/phybench/tasks'/TASK/'README.md',ROOT/'src/phybench/tasks'/TASK/'configs/README.md',ROOT/'assets'/TASK/'README.md'];missing=[]
    for p in docs:
        for target in re.findall(r'\]\(([^)]+)\)',p.read_text(encoding='utf8')):
            if '://' not in target and not target.startswith('#') and not (p.parent/target.split('#')[0]).exists():missing.append((str(p),target))
    assert not missing,missing
    write('link-check.json',json.dumps(dict(files=[str(p) for p in docs],missing=missing),indent=2))
    evidence={p.relative_to(B).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(B.rglob('*')) if p.is_file() and p.name not in ('review-bundle.zip','evidence-manifest.json')};write('evidence-manifest.json',json.dumps(dict(algorithm='sha256',files=evidence),indent=2))
    with zipfile.ZipFile(B/'review-bundle.zip','w',zipfile.ZIP_DEFLATED) as z:
        for name in ('report.md','inventory.md','session-summary.md','remaining-work.md','review.patch','changed-files.json','identity-check.json','test-ledger.json','evidence-manifest.json'):z.write(B/name,name)
        z.write(ROOT/'src/phybench/tasks'/TASK/'README.md','task-card.md')
    print(json.dumps(dict(unique_tests=len(ids),main=len(matrix),independent=len(independent),science=len(science),guesses=1600,max_calls=max_calls,max_matrix_error=max_error,baseline_minimum=baseline,evidence_files=len(evidence))))
if __name__=='__main__':main()
