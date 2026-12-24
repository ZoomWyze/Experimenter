"""Refresh v3 documentation and hash manifests without relabelling old renders."""
import hashlib
import argparse
import importlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
NAMES = ('buffer_prep', 'spectral_mixture_prep', 'refraction', 'ph_meter_fault', 'rc_circuit_fault')


def digest(path): return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--reference-report', type=Path)
    parser.add_argument('--usd-report', type=Path)
    args = parser.parse_args()
    for name in NAMES:
        task = ROOT/'src/phybench/tasks'/name
        assets = ROOT/'assets'/name
        contract = importlib.import_module(f'phybench.tasks.{name}.contract')
        p = task/'README.md'
        s = p.read_text(encoding='utf-8').replace('试点科学版本 `2.0`', '试点科学版本 `3.0`')
        s = s.replace('passed由全部结果要求确定；', 'passed由科学结果正确与证据充分共同确定，并要求有效提交和预算合规；')
        s = s.replace('取消规定过程的门控：先假设、固定取点/复测数量、指定预测JSON和锁定流程均不控制成功。不可补偿的科学结果要求见上节，机器可读项位于outcome.checks。运行资源与物理操作前置条件仍执行。',
            '不恢复加权评分、强制先写假设或固定工具顺序。新增必要的证据充分性核验，依据真实采集、独立验证和对象版本；具体可辨识性与复测要求在工具合同公开。科学检查位于 outcome.checks，证据检查位于 outcome.evidence_checks；运行资源与物理操作限制仍执行。')
        s = s.replace('版本 `2.0` 为结果协议试点', '版本 `3.0` 为科学结果与证据双布尔协议')
        marker = '\n### 3.0 题面与证据合同\n'
        s = s.split(marker)[0]
        s += marker+'\n'+contract.TASK_PROMPT_ZH+'\n\n'
        s += '完整中文容差、每档结论和证据要求见[五项实验 3.0 协议](../../../../docs/five-experiment-evidence-v3.md)。'
        s += '运行时英文题面不夹带工具字段；submit/help 提供详细合同。证据直接读取采集记录，可选 measurements 抄录仍只作诊断。\n'
        p.write_text(s, encoding='utf-8')
        p = task/'configs/README.md'
        s = p.read_text(encoding='utf-8')
        marker = '\n## 当前 3.0 证据配置\n'
        s = s.split(marker)[0] + marker + '\n科学结果容差保持不变，证据协议为 acquired-evidence-v1。'
        s += '具体条件在 ../contract.py 与 ../evidence.py；evidence_v3.json 为版本索引。旧梯度文件是历史配置，不覆盖当前 TaskSpec。'
        s += 'L1/L2 仍配对，L3 结构偏移；不得把隐藏条件写入模型题面或仪器贴图。\n'
        p.write_text(s, encoding='utf-8')
        (task/'configs/evidence_v3.json').write_text(json.dumps(dict(task=name, task_version='3.0',
            evidence_protocol='acquired-evidence-v1', scientific_tolerances='unchanged from 2.0',
            evidence_implementation='../evidence.py', public_contract='../contract.py',
            success='valid_submission AND scientific_result_correct AND evidence_sufficient AND within_budget'),
            ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
        p = assets/'README.md'; s = p.read_text(encoding='utf-8').replace('任务版本 `2.0`', '任务版本 `3.0`')
        s = s.replace('当前任务2.0采用', '历史2.0采用')
        marker = '\n## 当前 3.0 资产合同\n'
        s = s.split(marker)[0] + marker
        s += '\n科学结果与证据充分性同时核验；题面、工具合同、参考策略和证据读取接口已同步。'
        s += '几何、材质与显示量程未改变，故复用原 USD/贴图，不伪称重新渲染。'
        s += 'outcome-pilot-manifest.json 固定当前源码与资产哈希；history/ 保留旧清单。'
        s += '3.0 真实 RTX、人工读图及模型评测状态为未运行；CPU 显示 oracle 不是视觉验收。'
        s += '\n\n详细要求见[五项实验 3.0 协议](../../docs/five-experiment-evidence-v3.md)。\n'
        p.write_text(s, encoding='utf-8')
        manifest = assets/'outcome-pilot-manifest.json'
        old = json.loads(manifest.read_text(encoding='utf-8')) if manifest.exists() else {}
        if old.get('task_version') != '3.0' and old:
            history = assets/'history'; history.mkdir(exist_ok=True)
            target = history/f"outcome-pilot-v{old['task_version']}-manifest.json"
            if not target.exists(): target.write_bytes(manifest.read_bytes())
        payload = dict(task=name, task_version='3.0', evaluation_protocol='scientific-outcome-v1',
            evidence_protocol='acquired-evidence-v1', condition_protocol='baseline-observation-structure-v1',
            geometry_policy='reuse unchanged geometry, textures and instrument rendering; no new RTX claim',
            rtx_acceptance='not_run_for_3.0', human_reading_acceptance='not_run_for_3.0',
            real_model_evaluation='not_run_for_3.0',
            files_sha256={p.relative_to(assets).as_posix():digest(p) for p in sorted(assets.rglob('*'))
                if p.is_file() and p != manifest and 'history' not in p.relative_to(assets).parts},
            source_sha256={p.relative_to(ROOT).as_posix():digest(p) for p in sorted(task.rglob('*'))
                if p.is_file() and p.suffix in ('.py','.json','.md') and '__pycache__' not in p.parts},
            shared_source_sha256={str(p):digest(ROOT/p) for p in (
                Path('src/phybench/core/outcomes.py'),Path('src/phybench/core/evidence_outcomes.py'),
                Path('src/phybench/robot_free/evidence_receipts.py'),
                Path('src/phybench/studio/catalog.py'),Path('tools/evaluation/run_numerical_model.py'))})
        if args.reference_report:
            report = json.loads(args.reference_report.read_text(encoding='utf-8'))
            rows = [r for r in report['rows'] if r['task'] == name]
            payload['local_reference_matrix'] = dict(passed=sum(r['passed'] for r in rows), total=len(rows),
                tracks=['numeric', 'privileged_visual'], kind=report['kind'],
                report_sha256=digest(args.reference_report),
                evaluator_sha256=sorted({r['evaluator_sha256'] for r in rows}))
        if args.usd_report:
            report = json.loads(args.usd_report.read_text(encoding='utf-8'))
            payload['local_structure_audit'] = dict(next(r for r in report['rows'] if r['task'] == name),
                failures=report['failures'], kind=report['kind'], report_sha256=digest(args.usd_report))
        manifest.write_text(json.dumps(payload, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')


if __name__ == '__main__': main()
