"""Counterexamples with explicit expected outcomes and retained mutated inputs."""
import copy
import importlib
import math
from pathlib import Path
from six_audit_artifacts import TASKS, write


def encode_nonfinite(value):
    if isinstance(value,float) and not math.isfinite(value):
        return {'nonfinite_python_probe':repr(value)}
    if isinstance(value,dict): return {k:encode_nonfinite(v) for k,v in value.items()}
    if isinstance(value,list): return [encode_nonfinite(v) for v in value]
    return value


def contradictory_rc(lab):
    from phybench.tasks.rc_circuit_fault.model import METER_OHM
    answer=lab.submitted_answer; r=answer['resistance_ohm']; c=answer['capacitance_uf']*1e-6
    g=answer['leakage_us']*1e-6; displays={r['reading_id']:r for r in lab._displayed}; curves={}
    for row in lab.records:
        if row['before_repair'] and row['selection']=='device': curves.setdefault(row['cycle_id'],[]).append(row)
    for i,curve in enumerate(curves.values()):
        contact=(i+1)*9000.; conductance=1/(r+contact)+g+1/METER_OHM; zero=curve[0]['capacitor_v']
        for point in curve[1:]:
            source=point['supply_v'] if point['mode']=='charge' else 0.
            steady=source/(r+contact)/conductance
            point['capacitor_v']=steady+(zero-steady)*math.exp(-point['elapsed_s']*conductance/c)
            displays[point['ids'][-1]]['value']=point['capacitor_v']


def run(out):
    rows=[]; fixtures=out/'probe-fixtures'; fixtures.mkdir(exist_ok=False)
    for task in TASKS:
        api=importlib.import_module(f'phybench.tasks.{task}.robot_free')
        lab=api.create_lab(seed=0,difficulty='L1',output_dir=fixtures/task/'reference')
        api.reference_solve(lab)
        def record(name, fixture, answer, expected):
            try:
                r=api.evaluate_episode(fixture,answer)
                values=dict(valid=r['valid'],science=r['outcome']['scientific_result_correct'],
                            evidence=r['outcome']['evidence_sufficient'],success=r['passed'])
                passed=all(values[k]==v for k,v in expected.items())
                row=dict(task=task,probe=name,expected=expected,actual=values,passed=passed,
                         failed_gates=r['failed_gates'])
                write(fixtures/task/name/'result.json',encode_nonfinite(r))
                write(fixtures/task/name/'answer.json',encode_nonfinite(answer))
                write(fixtures/task/name/'transcript.json',encode_nonfinite(fixture.transcript))
                write(fixtures/task/name/'displays.json',encode_nonfinite({k:getattr(fixture,k) for k in
                    ('_displayed','measurements','records') if hasattr(fixture,k)}))
            except Exception as exc:
                row=dict(task=task,probe=name,expected=expected,passed=False,error=repr(exc))
            rows.append(row)
        record('reference',lab,lab.submitted_answer,dict(valid=True,science=True,evidence=True,success=True))
        field={'gravity':'g_estimate_m_s2','ph_meter_fault':'slope','refraction':'cauchy_a',
               'rc_circuit_fault':'capacitance_uf','buffer_prep':'final_ph','spectral_mixture_prep':'product_a_mm'}[task]
        for label,value in [('string','1'),('bool',True),('nan',float('nan')),('inf',float('inf')),
                            ('huge_integer',10**400),('negative_huge_integer',-10**400)]:
            answer=copy.deepcopy(lab.submitted_answer); answer[field]=value
            record('numeric_'+label,lab,answer,dict(valid=False,science=False,evidence=False,success=False))
        if task in ('ph_meter_fault','rc_circuit_fault'):
            a=copy.deepcopy(lab.submitted_answer); a['fault_type']='offset_and_slope' if task=='ph_meter_fault' else 'poor_contact'
            record('unsupported_label',lab,a,dict(science=False,evidence=False,success=False))
        clone=copy.deepcopy(lab)
        clone._transcript.extend([dict(type='tool_call',name='help',arguments={}) for _ in range(201)])
        record('over_budget',clone,clone.submitted_answer,dict(valid=True,science=True,evidence=True,success=False))
        if task=='rc_circuit_fault':
            clone=copy.deepcopy(lab); contradictory_rc(clone)
            record('contradictory_contact_cycles',clone,clone.submitted_answer,dict(evidence=False,success=False))
            visual=api.create_visual_lab(seed=0,difficulty='L1',output_dir=fixtures/task/'unreceived')
            visual.reset_capacitor()
            from phybench.core.outcomes import event_diagnostics
            a=dict(measurements=[{k:r[k] for k in ('reading_id','instrument','value','unit')} for r in visual._displayed])
            report=event_diagnostics(visual,a,{'capacitor_v':.0005})
            write(fixtures/task/'unreceived'/'report.json',report)
            write(fixtures/task/'unreceived'/'answer.json',a)
            rows.append(dict(task=task,probe='undelivered_visual_report',actual=report,
                             expected=dict(reading_accuracy=0.),passed=report['reading_accuracy']==0.))
    data=dict(rows=rows,total=len(rows),passed=all(r['passed'] for r in rows),
              note='NaN/Inf are Python robustness probes, represented by explicit marker objects in retained inputs; huge integers are valid JSON numbers.')
    write(out/'probes.json',data); print('probes',data['passed'],len(rows),[r for r in rows if not r['passed']],flush=True)
    return data['passed']
