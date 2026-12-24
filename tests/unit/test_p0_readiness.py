"""P0 fault injection uses fake providers and development seeds only."""
import copy
import json
import tempfile
import unittest
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch
from phybench.studio.session_requests import create_once, CreationGone
from tools.evaluation import formal_matrix as matrix
from tools.evaluation import run_studio_benchmark as runner

class CreationTests(unittest.TestCase):
    def test_lost_response_returns_same_lab_and_conflicting_arguments_fail(self):
        with tempfile.TemporaryDirectory() as directory:
            sessions={}
            def new():
                session=SimpleNamespace(session_id='a'*16)
                sessions[session.session_id]=session
                return session
            factory=Mock(side_effect=new)
            first=create_once(directory,'b'*32,{'seed':1},sessions,factory)
            self.assertIs(create_once(directory,'b'*32,{'seed':1},sessions,factory),first)
            factory.assert_called_once()
            with self.assertRaises(ValueError):create_once(directory,'b'*32,{'seed':2},sessions,factory)
            with self.assertRaises(CreationGone):create_once(directory,'b'*32,{'seed':1},{},factory)
            factory.assert_called_once()

    def test_crash_during_creation_leaves_reservation_and_never_recreates(self):
        with tempfile.TemporaryDirectory() as directory:
            factory=Mock(side_effect=OSError('crash'))
            with self.assertRaises(OSError):create_once(directory,'b'*32,{}, {},factory)
            with self.assertRaises(CreationGone):create_once(directory,'b'*32,{}, {},factory)
            factory.assert_called_once()

    def test_creation_transport_retries_persist_same_request_key(self):
        with tempfile.TemporaryDirectory() as directory:
            client=Mock();client.create.side_effect=[OSError('response lost'),{'session_id':'one'}]
            with patch.object(runner.time,'sleep'):
                result=runner.create_session(client,Path(directory),'buffer_prep',1,'L4','fake',{},2,0,[])
            self.assertEqual(result['session_id'],'one')
            calls=client.create.call_args_list
            self.assertEqual(calls[0].kwargs['request_id'],calls[1].kwargs['request_id'])
            self.assertEqual(len(calls[0].kwargs['request_id']),32)

    def test_missing_live_session_recovers_committed_result(self):
        client=Mock();client.events.side_effect=runner.SessionGone('gone')
        client.evaluation.return_value={'status':'failed'}
        events,result=runner.wait_episode(client,'gone',1,0,1,[])
        self.assertEqual(result,{'status':'failed'})
        client.start.assert_not_called()

class RuntimeTests(unittest.TestCase):
    def test_numeric_guard_blocks_changed_runtime_before_provider_request(self):
        from tools.evaluation.run_numerical_model import NumericalAgent
        agent=NumericalAgent.__new__(NumericalAgent)
        agent.client=SimpleNamespace(config=SimpleNamespace(model='fake'))
        agent.request_contract=lambda: {'tools':['help']}
        agent._instructions=lambda: 'fixture'
        with patch('phybench.core.provenance.capture_provenance',return_value={'source':'one'}):
            agent._check_benchmark_identity()
            agent._check_benchmark_identity()
        with patch('phybench.core.provenance.capture_provenance',return_value={'source':'two'}):
            with self.assertRaisesRegex(RuntimeError,'identity changed'):
                agent._request_model(tools=[])

    def test_session_result_index_survives_manager_restart_and_rejects_escape(self):
        import os, threading
        with patch.dict(os.environ, {'PHYBENCH_STUDIO_ACCESS_TOKEN':'test-only-'+'x'*32}):
            from phybench.studio import server
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);out=root/'episode';out.mkdir()
            (out/'result.json').write_text('{"status":"failed"}')
            index=root/'.session-index';index.mkdir()
            pointer=index/('a'*16+'.json')
            pointer.write_text(json.dumps({'output_directory':'episode'}))
            manager=server.SessionManager.__new__(server.SessionManager)
            manager.sessions={};manager.lock=threading.RLock()
            with patch.object(server,'RUN_ROOT',root):
                self.assertEqual(manager.result_path('a'*16),out/'result.json')
                pointer.write_text(json.dumps({'output_directory':'../outside'}))
                with self.assertRaises(ValueError):manager.result_path('a'*16)
                with self.assertRaises(KeyError):manager.result_path('../bad')

class MatrixTests(unittest.TestCase):
    def plan(self,**kwargs):
        selected=sorted(t.id for t in matrix.BUILTIN_TASKS.values() if t.metadata.get('task_type')=='preparation')[:10]
        return matrix.build_plan({'fake':{'model':'fixture-only'}},[1,2],1,'a'*64,task_ids=selected,development=True,**kwargs)

    def record(self,root,plan,cell=None,attempt=1,status='passed',failure_class=None):
        cell=cell or plan['cells'][0]
        passed=status=='passed';infra=status=='infra_error'
        result=dict(task=cell['task'],version=cell['version'],seed=cell['seed'],difficulty=cell['level'],
            status=status,valid=not infra and status!='invalid',passed=passed,failure_class=failure_class,
            outcome=dict(scientific_result_correct=None if infra else passed,
                         budget_compliant=None if infra else True,complete_task_success=passed))
        prefix=cell['cell_id']+str(attempt)
        artifacts={}
        for role,data in [('result',result),('full_result',{'result':result}),('transcript',[])]+(
                [('trajectory',[]),('model_inputs',[])] if cell['track']=='visual' else []):
            path=root/(prefix+role+'.json');matrix.save(path,data)
            artifacts[role]=dict(path=path.name,sha256=matrix.file_digest(path))
        return dict(cell_id=cell['cell_id'],attempt=attempt,plan_sha256=plan['plan_sha256'],
                    release_manifest_sha256=plan['release_manifest_sha256'],result=result,artifacts=artifacts)

    def test_complete_cartesian_and_tamper_rejection(self):
        plan=self.plan();self.assertEqual(len(plan['cells']),160)
        self.assertEqual(len({c['cell_id'] for c in plan['cells']}),160)
        for change in ('omission','duplicate','version'):
            bad=copy.deepcopy(plan)
            if change=='omission':bad['cells'].pop()
            elif change=='duplicate':bad['cells'].append(bad['cells'][0])
            else:bad['cells'][0]['version']='old'
            bad['plan_sha256']=matrix.digest({k:v for k,v in bad.items() if k!='plan_sha256'})
            with self.assertRaises(ValueError):matrix.validate_plan(bad)

    def test_selected_fifty_are_complete_and_exclusions_are_not_scheduled(self):
        selection=matrix.read(Path('tools/evaluation/formal_50_tasks.json'))
        tasks=selection['tasks']
        self.assertEqual(len(tasks),50)
        self.assertFalse(set(tasks)&set(selection['excluded']))
        kinds=[matrix.BUILTIN_TASKS.get(t).metadata['task_type'] for t in tasks]
        self.assertEqual([kinds.count(k) for k in ('identification','diagnosis','preparation')],[29,11,10])
        plan=matrix.build_plan({'fixture':{'model':'fixture'}},[7],1,'a'*64,task_ids=tasks,development=True)
        self.assertEqual(len(plan['cells']),400)
        self.assertEqual(len({c['cell_id'] for c in plan['cells']}),400)
        self.assertEqual(set(plan['tasks']),set(tasks))
        matrix.validate_plan(plan,tasks)
        reduced=matrix.build_plan({'fixture':{'model':'fixture'}},[7],1,'a'*64,task_ids=tasks[:-1],development=True)
        with self.assertRaises(ValueError):matrix.validate_plan(reduced,tasks)
        for bad in ([],tasks+[tasks[0]],tasks+['unknown']):
            with self.assertRaises(ValueError):
                matrix.build_plan({'fixture':{'model':'fixture'}},[7],1,'a'*64,task_ids=bad,development=True)

    def test_frozen_plan_can_be_audited_after_registry_changes(self):
        plan = matrix.build_plan({'fixture': {'model': 'fixture'}}, [7], 1, 'a' * 64,
                                 task_ids=['gravity'], development=True)
        with tempfile.TemporaryDirectory() as tmp, patch.object(matrix, 'BUILTIN_TASKS', {}):
            report = matrix.audit(plan, [], tmp)
        self.assertEqual(report['planned'], 8)
        self.assertEqual(report['missing'], 8)
        with self.assertRaisesRegex(ValueError, 'expected task selection'):
            matrix.validate_plan(plan, ['circuit'])

    def test_cli_requires_planner_to_run_from_release_snapshot(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            p=subprocess.run([sys.executable,str(Path(matrix.__file__).resolve()),'plan',
                '--models',str(root/'model.json'),'--seeds','7','--repetitions','1',
                '--release-manifest',str(root/'manifest.json'),'--release-source',str(root),
                '--tasks','gravity','--development','--output',str(root/'plan.json')],
                capture_output=True,text=True)
            self.assertNotEqual(p.returncode,0)
            self.assertIn('run the planner from the verified release snapshot',p.stderr)
            self.assertFalse((root/'plan.json').exists())

    def test_seed_domains_and_explicit_formal_settings(self):
        for seed,dev in [(1000,True),(999,False),(True,True)]:
            with self.assertRaises(ValueError):matrix.build_plan({'fake':{'model':'fake'}},[seed],1,'a'*64,development=dev)
        with self.assertRaises(ValueError):matrix.build_plan({'fake':{'model':'fake'}},[1000],1,'a'*64)

    def test_formal_sampling_and_model_revision_are_mandatory(self):
        selected=['gravity']
        base=dict(provider='fixture',model='route-alias',reasoning_effort='low',max_output_tokens=8192,
                  temperature=0.0,top_p=1.0,api_seed=None,model_revision='immutable-r42',
                  request_contracts={'gravity':{'cli':'b'*64,'visual':'c'*64}})
        matrix.build_plan({'frozen':base},[1000],1,'a'*64,task_ids=selected)
        levels = {f'L{i}': str(i)*64 for i in range(1,5)}
        for invalid in (dict(levels,L4=''), dict(levels,L5='5'*64), {'L1':levels['L1']}):
            settings = dict(base, request_contracts={'gravity':{'cli':invalid,'visual':'c'*64}})
            with self.assertRaisesRegex(ValueError,'every level'):
                matrix.build_plan({'frozen':settings},[1000],1,'a'*64,task_ids=selected)
        omitted={k:v for k,v in base.items() if k not in ('temperature','top_p')}
        matrix.build_plan({'frozen':omitted},[1000],1,'a'*64,task_ids=selected)
        for change in ({'temperature':0.2},{'top_p':.9},{'model_revision':''},{'max_output_tokens':4096},{'visual_reader_max_output_tokens':16384}):
            with self.assertRaises(ValueError):
                matrix.build_plan({'frozen':{**base,**change}},[1000],1,'a'*64,task_ids=selected)
        missing={k:v for k,v in base.items() if k!='model_revision'}
        with self.assertRaises(ValueError):matrix.build_plan({'frozen':missing},[1000],1,'a'*64,task_ids=selected)
        historical = matrix.build_plan({'frozen': dict(base)}, [1000], 1, 'a'*64, task_ids=selected)
        historical['models']['frozen']['max_output_tokens'] = 4096
        historical['plan_sha256'] = matrix.digest({k: v for k, v in historical.items() if k != 'plan_sha256'})
        matrix.validate_plan(historical,selected)

    def test_missing_is_in_denominator_and_pairs_are_not_invented(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);plan=self.plan();record=self.record(root,plan)
            report=matrix.audit(plan,[record],root)
            self.assertEqual(report['missing'],159);self.assertFalse(report['matrix_complete'])
            stratum=next(s for s in report['strata'] if s['complete_success'])
            self.assertEqual(stratum['complete_rate'],.5)
            self.assertTrue(all(p['paired_difference'] is None for p in report['paired']))

    def test_artifact_tamper_duplicate_mixed_release_and_illegal_scientific_retry(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);plan=self.plan();r=self.record(root,plan,status='failed')
            retry=self.record(root,plan,attempt=2)
            for records in ([r,r],[r,retry],[dict(r,release_manifest_sha256='b'*64)]):
                with self.assertRaises(ValueError):matrix.audit(plan,records,root)
            (root/r['artifacts']['result']['path']).write_text('{}')
            with self.assertRaises(ValueError):matrix.audit(plan,[r],root)

    def test_infra_retry_retained_and_full_paired_statistics(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);plan=self.plan();records=[]
            for cell in plan['cells']:
                records.append(self.record(root,plan,cell,status='passed' if cell['track']=='visual' else 'failed'))
            records[0]=self.record(root,plan,attempt=1,status='infra_error',failure_class='service_crash')
            records.append(self.record(root,plan,attempt=2,status='failed'))
            report=matrix.audit(plan,records,root)
            self.assertTrue(report['matrix_complete']);self.assertEqual(report['attempt_infra'],1)
            self.assertEqual(report['attempts'],161)
            self.assertEqual(report['macro_complete_rate']['fake'],{'cli':0.,'visual':1.})
            self.assertTrue(all(p['paired_difference']==1. and p['ci95']==[1.,1.] for p in report['paired']))

    def test_formal_audit_requires_actual_runtime_model_and_contract_identity(self):
        tasks=self.plan()['tasks']
        settings=dict(provider='fixture',model='not-executed',reasoning_effort='low',max_output_tokens=8192,
                      temperature=0.0,top_p=1.0,api_seed=None,model_revision='fixture-snapshot')
        models={'fixture':dict(settings,request_contracts={t:{'cli':'b'*64,'visual':'c'*64} for t in tasks})}
        models['fixture']['request_contracts'][sorted(tasks)[0]]['cli'] = {
            'L1':'b'*64, 'L2':'d'*64, 'L3':'e'*64, 'L4':'f'*64}
        plan=matrix.build_plan(models,[1000],1,'a'*64,task_ids=list(tasks))
        # This is an in-memory schema fixture, not a formal run or saved plan.
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);record=self.record(root,plan)
            with self.assertRaises(ValueError):matrix.audit(plan,[record],root)
            binding=dict(runtime=dict(release_manifest_sha256='a'*64,contract_sha256='b'*64),model_settings=settings)
            record['result']['model_revision']='fixture-snapshot'
            record['result']['observed_model_revisions']=['fixture-snapshot']
            record['result']['numeric_benchmark_identity']=binding
            for role,data in [('result',record['result']),('full_result',{'result':record['result']})]:
                path=root/record['artifacts'][role]['path'];matrix.save(path,data)
                record['artifacts'][role]['sha256']=matrix.file_digest(path)
            self.assertEqual(matrix.audit(plan,[record],root)['recorded'],1)
            wrong=copy.deepcopy(record)
            wrong['result']['numeric_benchmark_identity']['runtime']['contract_sha256']='d'*64
            for role,data in [('result',wrong['result']),('full_result',{'result':wrong['result']})]:
                path=root/wrong['artifacts'][role]['path'];matrix.save(path,data)
                wrong['artifacts'][role]['sha256']=matrix.file_digest(path)
            with self.assertRaisesRegex(ValueError,'binding mismatch'):
                matrix.audit(plan,[wrong],root)
            missing_revision=copy.deepcopy(record)
            missing_revision['result']['observed_model_revisions']=[]
            for role,data in [('result',missing_revision['result']),('full_result',{'result':missing_revision['result']})]:
                path=root/missing_revision['artifacts'][role]['path'];matrix.save(path,data)
                missing_revision['artifacts'][role]['sha256']=matrix.file_digest(path)
            with self.assertRaisesRegex(ValueError,'response model revision'):
                matrix.audit(plan,[missing_revision],root)
            bad=copy.deepcopy(record);bad['result']['numeric_benchmark_identity']['model_settings']['model']='different'
            for role,data in [('result',bad['result']),('full_result',{'result':bad['result']})]:
                path=root/bad['artifacts'][role]['path'];matrix.save(path,data)
                bad['artifacts'][role]['sha256']=matrix.file_digest(path)
            with self.assertRaises(ValueError):matrix.audit(plan,[bad],root)

    def test_nonfinite_json_overflow_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'bad.json'
            for value in ('NaN','Infinity','1e999'):
                path.write_text('{"x":'+value+'}')
                with self.assertRaises(ValueError):matrix.read(path)

if __name__=='__main__':unittest.main()
