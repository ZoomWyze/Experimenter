"""Development fixtures: real tool acquisitions, distinct feasible quality levels.

These controlled candidate variations test scoring, not model capability. Visual
references use the privileged CPU display oracle, not pixel recognition.
"""
import argparse
import copy
import json
import tempfile
from pathlib import Path

from phybench.robot_free.plugins import get_robot_free_plugin


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',required=True)
    args=parser.parse_args()
    output=Path(args.output)
    output.parent.mkdir(parents=True,exist_ok=True)
    results=[]

    def save(task,variant,lab,plugin,answer=None):
        result=plugin.evaluate_episode(lab,answer or lab.submitted_answer)
        results.append(dict(task=task,variant=variant,passed=result['passed'],score=result['score'],
            quality=result['score_components']['parameter_accuracy'],failed_gates=result['failed_gates'],
            version=result['version'],details=result.get('details')))
        output.write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf-8')

    with tempfile.TemporaryDirectory() as directory:
        counter=0
        def lab_for(task):
            nonlocal counter
            counter+=1
            plugin=get_robot_free_plugin(task)
            return plugin,plugin.create_lab(seed=0,difficulty='L1',output_dir=Path(directory)/str(counter))

        for task,params in {
            'conductometric_kinetics':[('k_ref',.08,True),('activation_energy_kj_mol',.08,True),('effective_ester_fraction',.04,False)],
            'calorimeter_fault_diagnosis':[('cup_heat_capacity_j_k',.10,True),('heat_loss_w_k',.15,True),('probe_time_constant_s',.15,True),('solid_specific_heat_j_kg_k',.10,True)],
        }.items():
            plugin,lab=lab_for(task);plugin.reference_solve(lab)
            for fraction in (.1,.5,.95):
                answer=copy.deepcopy(lab.submitted_answer)
                for key,tol,relative in params:
                    truth=lab.truth()[key]
                    answer[key]=truth+fraction*tol*(abs(truth) if relative else 1)
                save(task,fraction,lab,plugin,answer)

        for task,field,deltas in (
            ('opamp_distortion_diagnosis','predicted_output_v',(0.,.015,.035)),
        ):
            for delta in deltas:
                plugin,lab=lab_for(task)
                original=lab.commit_diagnosis
                def commit(_original=original,_field=field,_delta=delta,**kwargs):
                    kwargs[_field]+=_delta
                    return _original(**kwargs)
                lab.commit_diagnosis=commit
                plugin.reference_solve(lab)
                save(task,delta,lab,plugin)

        task='column_chromatography_prep'
        for factor in (.7,.85,1.):
            plugin,lab=lab_for(task)
            original=lab.transfer_fraction
            def transfer(fraction_id,mass_mg,_original=original,_factor=factor):
                return _original(fraction_id=fraction_id,mass_mg=mass_mg*_factor)
            lab.transfer_fraction=transfer
            plugin.reference_solve(lab)
            save(task,factor,lab,plugin)

    for task in sorted({r['task'] for r in results}):
        passed=[r for r in results if r['task']==task and r['passed']]
        qualities={r['quality'] for r in passed}
        print(task,'passing',len(passed),'distinct passing qualities',len(qualities),flush=True)
        assert len(qualities)>=3,(task,passed)


if __name__=='__main__': main()
