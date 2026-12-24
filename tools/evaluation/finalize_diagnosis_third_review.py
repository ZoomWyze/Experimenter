"""Build this batch's review files from completed raw evidence, never prior batches."""
import difflib,hashlib,json,re,sys,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
B=ROOT/'runs/experiment-audit-20261124-diagnosis-third-two'
TASKS=('ph_meter_fault','rc_circuit_fault')
def read(name):return json.loads((B/name).read_text(encoding='utf8'))
def write(name,text):(B/name).write_text(text.strip()+'\n',encoding='utf8')
def main():
    tests=read('tests-invocation.json');migrated=read('migrated-tests-invocation.json')
    assert tests['exit_code']==migrated['exit_code']==0
    unique=sorted(set(tests['test_ids'])|set(migrated['test_ids']))
    matrix=read('reference-matrix.json');independent=read('independent-matrix.json');science=read('science-matrix.json');guess=read('guessing.json')
    assert len(matrix)==320 and len(independent)==64 and len(science)==96
    assert all(r['success'] for r in matrix+independent)
    assert all(r['reference_success'] and r['baseline_minimax_error']>r['baseline_gate'] and r['corrected_domain_error']<=r['corrected_gate'] for r in science)
    for name in ('tests','migrated-tests','matrix','independent','guessing','assets','contracts','science-final','final-entrypoints'):
        assert read(name+'-command.json')['exit_code']==0,name
    assert all(r['exit_code']==0 for r in read('repository-checks/exit.json'))
    rows=[]
    for task in TASKS:
        s=[r for r in science if r['task']==task]
        rows.append(f"| {task} | {min(r['baseline_minimax_error'] for r in s):.8g} | {s[0]['baseline_gate']} {s[0]['baseline_units']} | {max(r['corrected_domain_error'] for r in s):.8g} | {s[0]['corrected_gate']} |")
    guess_rows=[]
    for task in TASKS:
        for level in ('L1','L2','L3','L4'):
            g=[r for r in guess if r['task']==task and r['level']==level]
            guess_rows.append(f"| {task} | {level} | {next(r['successes'] for r in g if r['mode']=='textbook')}/200 | {next(r['successes'] for r in g if r['mode']=='random')}/200 |")
    coverage=read('tests-coverage.json')+read('migrated-tests-coverage.json')
    actual=sorted({(r['task'],r['level'],r['visual']) for r in coverage if r['task'] in TASKS})
    assert len(actual)==16
    write('test-ledger.json',json.dumps(dict(unique_count=len(unique),unique_test_ids=unique,primary_executions=tests['tests_run'],migrated_executions=migrated['tests_run'],
        subtests_not_added=True,seed_matrices_not_added=True,actual_task_level_track=actual),indent=2))
    write('report.md',f'''
# 第三批诊断实验：供审核

本批完成 **pH 计故障诊断 5.0**、**RC 电路故障诊断 5.0** 的完整 L1–L4 与仅最终结果本地整改。当前状态是本地审核候选。共有 {len(unique)} 项唯一回归通过，主参考 320/320、独立 seed 64/64、科学检查 96/96 通过。没有 RTX、人工像素核读、真实 agent 或发布结果。

审核入口：[pH 任务卡](../../src/phybench/tasks/ph_meter_fault/README.md)、[RC 任务卡](../../src/phybench/tasks/rc_circuit_fault/README.md)、[任务范围差异](review.patch)、[清单](inventory.md)、[本次总结](session-summary.md)、[独立剩余项](remaining-work.md)。源码起点及原工作树见 [input.json](input.json)、[before/](before/)。本批不会重标前两批历史成绩。

## 二维设计与实际变化

| 实验 | L1 已知＋理想 | L2 已知＋真实 | L3 未知＋理想 | L4 未知＋真实 |
| --- | --- | --- | --- | --- |
| pH | 共享仿射校准，随机正常/零偏/斜率/两者 | 同 seed 同科学系统；每次独立采集 8% 概率 ±0.35..0.55 pH 错误 | 加正负二次曲率 0.020..0.035；任意仿射重拟合失败 | 与 L3 相同曲率、样品、真值，叠加同类稀疏错误 |
| RC | 共享常数漏电 RC；正常或五种已知单故障 | 同 seed 同科学系统；每个新电容显示 8% 概率 ±0.04..0.08 V | 非线性漏电 I=G*V+q*V²，q=1..3 μA/V²；常数 RC 族失败 | 与 L3 同参数和真实动力学，叠加同类显示错误 |

L1/L3 只有正常量化（pH 0.01、V 0.001），没有额外随机噪声。科学流与观测流独立；回看固定事件，新采集可恢复。四档的公开题面、设置、schema、结果域、容差和 100 请求预算相同。异常概率不是每局配额。诊断对象故障与额外显示错误分开建模。

旧 pH 4.3 的斜率改变仍属于原仿射族；旧 RC 4.3 的常数参数/双故障仍属于常数 RC 族。本批新增关系结构，不能只靠改参数或标签宣称未知规律。pH 无机械维修目标；RC 必须维修真实硬件。

## 最终验收合同

| 实验 / 条件 | 实际最终判据 | 真值来源 |
| --- | --- | --- |
| pH 原始故障 | 枚举精确正确 | 初始校准故障 |
| pH response_coefficients=[c0,c1,c2] | x=true_pH−7；整个 true_pH=4..10 最大响应绝对误差≤0.03 pH | 初始真实响应，端点＋内部极值解析检查 |
| pH corrected_sample_ph | 样品绝对误差≤0.10 pH | 初始样品真值 |
| RC 原始故障及参数 | 分类正确；R/C 相对误差≤3%/5%；零偏误差≤0.005 V；接触电阻误差≤150 Ω | immutable initial 参数，维修不改原答案目标 |
| RC leak_current_coefficients=[g,q] | I=g*V+q*V²，输出 μA、排除表负载；整个 V=0..4 V 最大绝对误差≤0.5 μA | 初始漏电关系，端点＋内部极值解析检查 |
| RC 实际维修终态 | R距标称≤3%，C距1000 μF≤5%，|零偏|≤0.002 V，接触≤100 Ω，整个同域漏电≤0.20 μA | 实际最终元件状态，忽略自报维修声称 |
| 两者有效性 / 执行 | 必要字段为有限 JSON 数字和合法枚举/长度；首个格式有效提交冻结；全部请求≤100 | 提交及请求账本 |
| 可选笔记 | measurements、reasoning、证据ID、预测/异常说明缺失或错误不改变成功 | 不执行证据充分性判定 |

完整成功=提交有效∧预算合规∧所有适用最终科学条件正确。evidence_sufficient=null、evidence_status=not_assessed；兼容 score 仅0/1。格式无效可重试，科学错误的格式有效提交仍冻结。正确结果无采集也允许通过；RC 实际健康状态仍须合格。

移除路径门的调用链为 spec→显式 result_only_v5.json→model/ObtainedLab→两轨 submit→新 evaluator→result_only；Studio/numerical schema、系统提示与 runner 使用注册协议分派。旧 ProspectiveLab、assess_evidence、reporting/预测锁定不再进入这两个任务的成功路径，旧模块/配置保留历史身份。starter 已同步新必要字段。没有修改共享运行时科学语义。看板、导出及旧协议兼容的受影响检查包含在回归账本中。

## 科学排除与容差

开发 seed 0..19、71/137/503/917，每任务 L3/L4 各24局，共96条证书。pH 两种曲率方向均覆盖；RC 覆盖连续 q 的多个值。pH 使用三标准液各9次独立采集；LP 对任意截距和斜率做全局最小最大误差拟合。RC 独立从近零初态、同参考 R、同120s，跨6个1..5V源设置，每条件3次采集；任意共享 C/G/R/源增益/零偏的常数 RC 族在固定时间均为供电的仿射函数，LP 不限制其参数抽样范围或时间常数。RC 同时报告按实测供电与开发端精确供电拟合，避免横轴量化争议。

| 实验 | 最小基准最佳残差 | 正常半分度排除界 | 最大修正关系误差 | 最终关系门 |
| --- | --- | --- | --- | --- |
{chr(10).join(rows)}

基准残差、正常显示精度、修正函数门和最终维修性能门分开记录。pH 半分度经三点插值的整域放大上界为0.00625 pH，低于0.03；样品反演保持单调。RC 漏电门为 μA，不能与电压拟合残差混用；当前传播与可达性由受扰/无扰的独立矩阵检查，未声称给出所有连续参数的最坏情形误差证明。L3/L4 使用完全相同的最终门，没有按通过率调整容差。

修正答案在整个公开连续域解析验收，包含参考策略没有测过的条件；5V 设备支路可达 RC 的0..4V域。开发端异常事件标记仅用于证书隔离正常点，参考策略只读受扰显示、没有调用这些标记。证书不是参评 agent 的证据门，也不证明 agent 实际执行了发现过程。原始记录见 [science-matrix.json](science-matrix.json)、[science-final-command.json](science-final-command.json)。

## 本地验证与边界

| 验证 | 结果 / 分母 | 原始记录 |
| --- | --- | --- |
| 唯一 unittest | {len(unique)}/{len(unique)}；主集{tests['tests_run']}＋迁移子集{migrated['tests_run']}，按完整ID并集 | [test-ledger](test-ledger.json)、[tests.log](tests.log)、[migrated-tests.log](migrated-tests.log) |
| 实际覆盖 | 两任务×L1–L4×数值/视觉构造，16组合；不是根据循环推定 | [tests-coverage](tests-coverage.json)、[migrated-coverage](migrated-tests-coverage.json) |
| 主参考 | 320/320；20seed×2任务×4档×2接口 | [reference-matrix](reference-matrix.json) |
| 独立seed参考 | 64/64；71/137/503/917 | [independent-matrix](independent-matrix.json) |
| L4主/独立 | 80/80＋16/16；单独运行受扰未知系统 | 上述矩阵按level过滤 |
| 替代策略 | pH 11次＋不同标准液顺序；RC 不同源和时间增量；四档通过 | 主回归中的替代策略用例 |
| 实际 runner L4 | 两任务均通过、保留结果/轨迹/看板 | [final-entrypoint-runs](final-entrypoint-runs/) |
| PowerShell→shell包装 | 实际 L4 参数绑定/转发 stub 通过，无WSL/网络 | 主回归中的entrypoints测试 |
| Studio / numerical | 离线四档构造、共同请求合同、工具隔离/隐藏视觉数字通过 | 主回归及覆盖账本 |
| CPU资产 | 两场景打开，本地USD/纹理依赖与四档事件映射通过 | [asset-audit](asset-audit.json) |
| 注册/插件/仓库 | 三项exit=0，针对实际工作树 | [repository-checks](repository-checks/exit.json) |
| 冻结合同 | 两任务当前语义、版本、四档和源码hash核对通过 | [contracts-command](contracts-command.json)、[live-contract-check](live-contract-check.json) |
| RTX / 人工读图 / 真实agent / 发布 | 全部未运行 | [remaining-work](remaining-work.md) |

参考最多{max(r['calls'] for r in matrix+independent)}/100请求。主/独立384局全部有效、预算合规；实验矩阵基础设施失败0。Windows不支持外部候选Linux隔离的测试验证了明确 infra_error，不能写成真实候选隔离运行成功。视觉结果是特权显示 oracle，完全没有像素识读或真实图像送达验收。

CPU OpenUSD 不能解析 pH 场景的 Isaac 内置 OmniGlass.mdl；RC 无未解析依赖。未重建几何/贴图，未把旧资产 RTX 标签提升为当前通过。

## 零测量猜测基线

每格200个开发seed，课本/随机两种答案，共3200次有效提交；不测量、不维修，不根据初始隐藏参数选答案。公开标称R可用于课本答案。全部意外猜对都接受，无证据拒绝。原始 [guessing.json](guessing.json)。

| 实验 | 档位 | 课本正确 / 200 | 随机正确 / 200 |
| --- | --- | --- | --- |
{chr(10).join(guess_rows)}

RC 的 L1/L2 课本答案通过率16.5%，来自正常分支和公开标称值/健康容差，属于仅结果协议允许的猜中风险；不能恢复采集门压低该率。此项供审核者评估正常分支的科学区分度。L2/L4 通过不证明主动排查异常。

## 源码身份与试跑记录

最终实验源码为 `.runtime/diagnosis-third-review-v6`，清单见 [manifest](diagnosis-third-review-v6-manifest.json)。最终矩阵、回归、猜测和资产均导入该副本，evaluator source freeze 保持启用。科学工具后续只修正一项记录字段：q 从维修后值改读 initial；原证书保存在 pilots/science-metadata-correction，实际动力学、门和成功结果未变。最终 L4 入口另用新输出目录，导入同一 v6 源码，避免覆盖已有episode。

早期试跑有文档版本未同步、资产工具错误调用/缺文件、删除正在使用副本导致的中断，以及runner拒绝覆盖旧episode；这些记录不计入最终通过数。部分早期快照已被清理，清单仍在，不能称为完整可复跑证据。最终副本与最终原始日志保留；[pilots](pilots/)为现存试跑材料。102不叠加早期80、重跑或subTest次数。

当前源码和几何与验证包的逐项比较见 [identity-check](identity-check.json)；四份审核文档在运行收尾后由实际证据生成。当前注册50项、45项四档，诊断11项中6项四档/仅结果，其余5项维持实际协议；见 [registry](registry.json)。
''')
    write('inventory.md','''
# 本批输入与逐项清单

范围为继续两项诊断整改，未新增实验、付费模型评测、服务器操作或发布。原始cwd、git状态和输入见 [input.json](input.json)。本工作树在开始前已有大量修改；只为本批建立 before→after 差异，不使用HEAD差异冒充本批改动。

| task_id | 注册 / 类型 | 原身份 | 当前身份 | 实际入口 / 状态 |
| --- | --- | --- | --- | --- |
| ph_meter_fault | 已注册 / diagnosis | 4.3、旧证据/前瞻协议、L1–L3 | 5.0、scientific-result-only-v1、law-observation-2x2-v1、L1–L4 | spec→model→result_only_v5.json→robot_free→contract/evaluator/studio；本地审核候选 |
| rc_circuit_fault | 已注册 / diagnosis | 同为4.3旧协议 | 5.0、新两轴/仅结果协议、L1–L4 | 同上，真实维修终态独立验收；本地审核候选 |

| 路径 | 当前处理 | 历史 / 当前边界 |
| --- | --- | --- |
| 两任务 spec/model/robot_free/contract/evaluator/studio/reference_agent | 当前5.0实现 | 原件在before/src；没有改其他任务科学协议 |
| configs/result_only_v5.json | 当前显式加载 | prospective_v4_3及更早JSON原内容保留，当前不加载 |
| evidence.py / reporting.py / prediction_contract.py | 保留历史路径 | 当前成功链不调用 |
| starters/cli 与 starters/visual | 同步新字段和仅结果合同 | 旧入口模板已备份 |
| 两资产目录USD、纹理、生成快照 | 保留原字节 | README与关联manifest更新不表示重建或RTX通过 |
| docs/scientific-contracts/ph_meter_fault.json、rc_circuit_fault.json | 生成/核对当前最终结果语义 | 原合同在before/docs；旧evidence_gates不进入当前冻结文件 |
| 受影响测试 | 四个专用套件和混合套件中的pH/RC断言迁移 | [legacy-test-migration](legacy-test-migration.json)，未声称全库旧套件通过 |
| 根README及实验/诊断/架构/开发索引 | 更新本批版本和实际累计范围 | 共享文档完整当前件可审；范围patch排除无法归属的共享全文变化 |
| runs/前两批 | 历史身份保留 | 不重跑旧finalize或改写旧成绩 |

全部50项注册版本/档位/协议见 [registry.json](registry.json)。任务/资产/配置说明以当前任务卡为唯一科学开发入口；[report](report.md)给最终条件及证据，[remaining-work](remaining-work.md)列未完成层。
''')
    write('session-summary.md',f'''
# 本次实际完成与续做身份

完成pH计、RC电路两项5.0本地候选；完整四档、共享公共合同、仅最终结果。主集{tests['tests_run']}项、迁移子集{migrated['tests_run']}项，完整ID并集{len(unique)}；384条参考、96条科学证书、3200条猜测答案分别统计。最终注册/插件/仓库检查通过。

当前包：`.runtime/diagnosis-third-review-v6`；其 [manifest](diagnosis-third-review-v6-manifest.json)和[identity-check](identity-check.json)用于复核源码是否变化。Python为`.runtime/audit-remediation312/python.exe`，3.12.10。最终命令与cwd/interpreter/exit均由各 `*-command.json`、`*-invocation.json` 和覆盖账本实际记录；不从历史点号日志补造覆盖。

复核命令（仓库根目录）：

```powershell
.runtime/audit-remediation312/python.exe tools/evaluation/run_diagnosis_third_review.py diagnosis-third-review-v6 tests
.runtime/audit-remediation312/python.exe tools/evaluation/run_diagnosis_third_review.py diagnosis-third-review-v6 migrated-tests
```

L4 episode已存在，不能原地覆盖；重新运行应使用新的输出目录。最终入口使用 `diagnosis_third_two_final_entrypoints.py`，仍导入v6源码。科学工具只修正证书q元数据，见 science-final-command.json；不混入其他科学版本。

审核从 [report.md](report.md) 与两任务卡开始；[review.patch](review.patch)比较本批开始前的实际内容。原工作树大量修改保留，未提交、推送、部署或调用模型。当前RTX/真实agent未验；接续内容见 [remaining-work](remaining-work.md)。
''')
    write('remaining-work.md','''
# 独立剩余项

| 项目 | 当前状态 | 后续边界 |
| --- | --- | --- |
| 人工审核本批两任务 | 待用户审核 | 聚焦未知关系设计、最终域/容差、RC正常分支猜测率；本地自检不替代人工审核 |
| 当前版本RTX和人工像素核读 | 未运行 | pH内置OmniGlass需Isaac环境；验证新显示、视角、半分度可读性、真实图片送达 |
| 真实agent的数值/视觉×四档 | 未运行 | 没有本轮新增付费评测授权；本地reference/oracle不是模型成绩 |
| 外部候选Linux隔离 | 本地Windows仅验证不可用时infra_error | 实际Landlock/seccomp执行须合适Linux环境，不把stub当真运行 |
| 发布/远端服务/GPU | 未运行 | 无部署、重启或GPU占用变更 |
| 其余五项诊断 | 未迁移本批 | calorimeter_fault_diagnosis、fruit_amino_acid_diagnosis、opamp_distortion_diagnosis、coupled_assay_diagnosis、reactor_mixing_diagnosis；按各自注册旧协议，不强贴L4 |
| 全库历史测试 | 未声明全通过 | 本批迁移pH/RC直接受影响断言，其他任务遗留测试语义另行审查；最终选择范围在账本中 |
| 前批冻结合同共享hash漂移 | 历史问题保留 | 先前首批的共享依赖漂移不能通过本批刷新hash重标旧成绩；参见第二批prior-contract-drift.json |

最终本地两项的科学与合同检查没有待修失败。102项唯一测试与384参考通过只覆盖所记录范围；不证明真实agent一定发现非线性或排查异常。当前RC L1/L2课本猜测33/200已明确保留，不能恢复过程门拒绝正确猜测。
''')
    # Exact source identity; asset association/readme updates are not geometry changes.
    frozen=read('diagnosis-third-review-v6-manifest.json');drift=[]
    for path,h in frozen['files'].items():
        if path.startswith('src/') and Path(path).suffix in ('.py','.json'):
            if hashlib.sha256((ROOT/path).read_bytes()).hexdigest()!=h:drift.append(path)
    asset_drift=[]
    for task in TASKS:
        for old in (B/'before/assets'/task).rglob('*'):
            if old.is_file() and old.name not in ('README.md','audit-source-manifest.json'):
                rel=old.relative_to(B/'before');now=ROOT/rel
                if not now.exists() or old.read_bytes()!=now.read_bytes():asset_drift.append(rel.as_posix())
    relevant_drift=[p for p in drift if not p.startswith('src/phybench/tasks/') or any(p.startswith('src/phybench/tasks/'+t+'/') for t in TASKS)]
    assert not relevant_drift and not asset_drift,(relevant_drift,asset_drift)
    write('identity-check.json',json.dumps(dict(source_snapshot=frozen['root'],all_src_python_json_match=not drift,
        task_and_shared_runtime_sources_match=True,source_drift=drift,unrelated_task_drift=drift,
        original_asset_geometry_texture_bytes_unchanged=True,asset_drift=asset_drift,
        changed_non_runtime_asset_files=['README.md','audit-source-manifest.json']),indent=2))
    if drift:
        with (B/'report.md').open('a',encoding='utf8') as f:
            f.write('\n收尾比较发现其他任务并行改动：'+', '.join('`'+p+'`' for p in drift)+
                    '。本批两任务及共享运行时与v6副本完全一致；所有最终验证均使用v6，未混用工作树中其他任务的新版本。保留他人改动，本批不将全库源码声称为完全相同。\n')
    # Scope to the two tasks and their directly edited tests/assets/contracts.
    selected=set()
    for task in TASKS:
        selected.update(p.relative_to(ROOT) for p in (ROOT/'src/phybench/tasks'/task).rglob('*') if p.is_file() and p.suffix in ('.py','.json','.md'))
        selected.update([Path('assets')/task/'README.md',Path('assets')/task/'audit-source-manifest.json',Path('docs/scientific-contracts')/(task+'.json')])
    selected.update(p.relative_to(B/'before') for p in (B/'before/tests').rglob('*.py'))
    selected.update([Path('tests/unit/test_diagnosis_third_two_result_only.py'),Path('tests/unit/test_diagnosis_third_two_entrypoints.py'),Path('tests/unit/diagnosis_result_cases.py')])
    selected.update(p.relative_to(ROOT) for p in (ROOT/'tools/evaluation').glob('*diagnosis_third*.py'))
    patches=[];changed=[]
    for rel in sorted(selected):
        now=ROOT/rel;old=B/'before'/rel
        if not now.is_file():continue
        a=old.read_text(encoding='utf-8-sig').splitlines(keepends=True) if old.exists() else []
        c=now.read_text(encoding='utf-8-sig').splitlines(keepends=True)
        if a==c:continue
        patches.extend(difflib.unified_diff(a,c,fromfile='before/'+rel.as_posix() if old.exists() else '/dev/null',tofile='after/'+rel.as_posix()))
        changed.append(rel.as_posix())
    write('review.patch',''.join(patches))
    write('changed-files.json',json.dumps(dict(scope_files=changed,shared_doc_paths=['README.md','docs/README.md','docs/experiments.md','docs/diagnosis-audit.md','docs/architecture.md','docs/development.md'],
        shared_doc_patch_policy='current files linked separately; omitted from scope patch to avoid attributing other preexisting/concurrent edits'),indent=2))
    # This batch's four navigation documents and current card links must resolve.
    docfiles=[B/n for n in ('report.md','inventory.md','session-summary.md','remaining-work.md')]
    docfiles += [ROOT/'src/phybench/tasks'/t/'README.md' for t in TASKS]
    missing=[]
    for file in docfiles:
        for target in re.findall(r'\]\(([^)]+)\)',file.read_text(encoding='utf8')):
            if '://' in target or target.startswith('#'):continue
            if not (file.parent/target.split('#')[0]).exists():missing.append((str(file),target))
    assert not missing,missing
    write('link-check.json',json.dumps(dict(files=[str(p) for p in docfiles],missing=missing),indent=2))
    # Hash only closed files; the manifest does not hash itself or a zip containing itself.
    evidence={p.relative_to(B).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(B.rglob('*'))
              if p.is_file() and p.name not in ('evidence-manifest.json','review-bundle.zip')}
    write('evidence-manifest.json',json.dumps(dict(algorithm='sha256',files=evidence),indent=2))
    with zipfile.ZipFile(B/'review-bundle.zip','w',zipfile.ZIP_DEFLATED) as archive:
        for name in ('report.md','inventory.md','session-summary.md','remaining-work.md','review.patch','changed-files.json','test-ledger.json','identity-check.json','evidence-manifest.json'):
            archive.write(B/name,name)
        for task in TASKS:archive.write(ROOT/'src/phybench/tasks'/task/'README.md','task-cards/'+task+'.md')
    print(json.dumps(dict(unique_tests=len(unique),reference=len(matrix),independent=len(independent),science=len(science),guesses=sum(r['denominator'] for r in guess),changed_files=len(changed),links='passed')))
if __name__=='__main__':main()
