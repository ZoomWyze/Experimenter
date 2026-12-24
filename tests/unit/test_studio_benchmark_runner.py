import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('runner', Path(__file__).resolve().parents[2] / 'tools/evaluation/run_studio_benchmark.py')
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

class FakeStudio:
    results = []
    created = 0
    enabled_tasks = ('gravity',)
    reasoning_tokens = 500

    def __init__(self, *args, **kwargs):
        self.sessions = {}

    def catalog(self):
        return {'benchmark_user_message':'fixed', 'tasks':[{'id': task} for task in self.enabled_tasks],
                'session_creation_protocol':'durable-idempotent-v1', 'retry_policy_version':m.RETRY_POLICY['version'], 'visual_retry_policy':{}}
    def identity(self, tasks, difficulty, model):
        result = dict(schema=m.IDENTITY_SCHEMA, runtime=dict(source_sha256='source',assets_sha256='assets'),
                      model_settings=dict(reasoning_effort='medium', api_seed=None,
                                          model_revision='resolved-snapshot', max_output_tokens=8192,
                                          visual_reader_max_output_tokens=8192), resolved_model='resolved',
                      tasks={t:dict(version='1.0',request_contract_sha256='contract') for t in tasks})
        return {**result,'sha256':m.fingerprint(result)}
    def create(self, task, seed, difficulty, model, benchmark_identity=None, request_id=None):
        type(self).created += 1
        session_id = str(self.created)
        self.sessions[session_id] = benchmark_identity
        return dict(session_id=session_id, session_mode='benchmark', seed=seed, difficulty=difficulty, model=model,benchmark_identity=benchmark_identity)
    def events(self, sid, after):
        return {'benchmark_started': True, 'busy': False, 'events': [
            {'seq': 1, 'type': 'model_response',
             'usage': {'output_tokens_details': {'reasoning_tokens': self.reasoning_tokens}}},
            {'seq': 2, 'type': 'status', 'terminal': True},
        ]}
    def evaluation(self, sid):
        status = self.results.pop(0)
        if isinstance(status, dict):
            return {**status, 'benchmark_identity': self.sessions[sid]}
        return dict(benchmark_identity=self.sessions[sid], status=status,valid=status != 'infra_error',passed=status == 'passed',score=0,details={},
                    failure_class='transient_transport' if status == 'infra_error' else None)

class RetryTests(unittest.TestCase):
    def test_runner_refuses_unprobed_unbaselined_dispatch(self):
        with tempfile.TemporaryDirectory() as temp:
            args=m.parser().parse_args(['--token','test','--task','gravity','--output',str(Path(temp)/'batch')])
            FakeStudio.created=0
            with patch.object(m,'StudioHTTP',FakeStudio):
                with self.assertRaisesRegex(RuntimeError,'either a gated anchor probe'):
                    m.run(args)
            self.assertEqual(FakeStudio.created,0)

    def test_process_health_guard_stops_dispatch_and_marks_partial_batch(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            baseline=root/'baseline.json'
            baseline.write_text(json.dumps({'schema_version': 2, 'probe_passed': True,
                                            'mean_reasoning_tokens_per_episode': 500,
                                            'mean_tool_requests': 10}), encoding='utf-8')
            class UnhealthyStudio(FakeStudio):
                enabled_tasks = ('gravity', 'circuit', 'buffer_prep', 'titration')
                reasoning_tokens = 0
                created = 0
                results = [dict(status='failed', valid=False, passed=False, tool_requests=1,
                                termination_reason='Model stopped without submitting')] * 4

            task_args = [value for task in UnhealthyStudio.enabled_tasks for value in ('--task', task)]
            args=m.parser().parse_args(['--token','test', *task_args, '--output',str(root/'batch'),
                                        '--process-baseline',str(baseline)])
            with patch.object(m,'StudioHTTP',UnhealthyStudio):
                self.assertEqual(m.run(args),2)
            summary=json.loads((root/'batch/summary.json').read_text(encoding='utf-8'))
            self.assertEqual(summary['batch_status'],'paused_for_process_health')
            self.assertEqual(len(summary['tasks']),3)
            self.assertTrue((root/'batch/guard-alert.json').exists())
            self.assertEqual(UnhealthyStudio.created,3)

    def test_formal_identity_accepts_omitted_sampling_and_rejects_partial_sampling(self):
        identity=FakeStudio().identity(['gravity'],'L1',None)
        self.assertIsNone(m.validate_identity(identity,['gravity']))
        partial=dict(identity)
        partial['model_settings']=dict(identity['model_settings'],temperature=0.0)
        partial.pop('sha256',None);partial['sha256']=m.fingerprint(partial)
        with self.assertRaisesRegex(m.IdentityMismatch,'omitted together'):
            m.validate_identity(partial,['gravity'])
        frozen_nonzero = dict(identity)
        frozen_nonzero['model_settings'] = dict(identity['model_settings'], temperature=0.6, top_p=0.95, max_output_tokens=16384, visual_reader_max_output_tokens=16384)
        frozen_nonzero.pop('sha256', None)
        frozen_nonzero['sha256'] = m.fingerprint(frozen_nonzero)
        with self.assertRaisesRegex(m.IdentityMismatch, 'exactly 8192'):
            m.validate_identity(frozen_nonzero, ['gravity'])

    def test_shuffle_and_recycle_every_run_deterministically(self):
        import random
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            baseline = root / 'baseline.json'
            baseline.write_text(json.dumps({'schema_version': 2, 'probe_passed': True,
                                            'mean_reasoning_tokens_per_episode': 500,
                                            'mean_tool_requests': 10}), encoding='utf-8')
            class MultiStudio(FakeStudio):
                enabled_tasks = ('gravity', 'circuit', 'buffer_prep', 'titration')
                created = 0
                results = [dict(status='passed', valid=True, passed=True, tool_requests=10,
                                outcome=dict(scientific_result_correct=True, complete_task_success=True,
                                             budget_compliant=True, observation_review_correct=True))] * 4

            expected_order = list(MultiStudio.enabled_tasks)
            random.Random(1000).shuffle(expected_order)
            task_args = [value for task in MultiStudio.enabled_tasks for value in ('--task', task)]
            args = m.parser().parse_args([
                '--token', 'test', *task_args, '--seed', '1000',
                '--output', str(root / 'batch'), '--process-baseline', str(baseline),
                '--shuffle', '--recycle-every', '2', '--recycle-command', 'echo recycle',
            ])
            with patch.object(m, 'StudioHTTP', MultiStudio), patch.object(m.subprocess, 'run') as sub_run:
                self.assertEqual(m.run(args), 0)
            summary = json.loads((root / 'batch/summary.json').read_text(encoding='utf-8'))
            self.assertEqual([r['task'] for r in summary['tasks']], expected_order)
            self.assertTrue(summary['shuffled'])
            self.assertEqual(sub_run.call_count, 1)
            self.assertEqual(summary['recycled_after_tasks'], [expected_order[1]])

    def test_crash_after_attempt_summary_recovers_without_new_episode(self):
        with tempfile.TemporaryDirectory() as temp:
            args=m.parser().parse_args(['--token','test','--task','gravity','--output',str(Path(temp)/'batch'),'--anchor-probe'])
            FakeStudio.created=0;FakeStudio.results=['failed']
            with patch.object(m,'StudioHTTP',FakeStudio):
                self.assertEqual(m.run(args),0)
                summary=next(Path(args.output).glob('*/summary.json'))
                summary.unlink()
                args.resume=True
                self.assertEqual(m.run(args),0)
            self.assertEqual(FakeStudio.created,1)
            self.assertEqual(json.loads(summary.read_text())['status'],'failed')

    def test_crash_after_result_recovers_without_start_or_second_episode(self):
        with tempfile.TemporaryDirectory() as temp:
            args=m.parser().parse_args(['--token','test','--task','gravity','--output',str(Path(temp)/'batch'),'--anchor-probe'])
            FakeStudio.created=0;FakeStudio.results=['failed']
            with patch.object(m,'StudioHTTP',FakeStudio):
                self.assertEqual(m.run(args),0)
                for path in Path(args.output).glob('**/summary.json'):path.unlink()
                args.resume=True
                with patch.object(FakeStudio,'events',side_effect=AssertionError('must use committed result')):
                    self.assertEqual(m.run(args),0)
            self.assertEqual(FakeStudio.created,1)

    def test_default_uses_all_formal_tasks_in_manifest_order(self):
        formal_tasks = m.formal_task_ids()

        class FullCatalog(FakeStudio):
            enabled_tasks = (*reversed(formal_tasks), 'development_fixture')
            results = [dict(status='passed', valid=True, passed=True, tool_requests=10,
                            outcome=dict(scientific_result_correct=True, complete_task_success=True,
                                         budget_compliant=True, observation_review_correct=True))] * len(formal_tasks)

        with tempfile.TemporaryDirectory() as temp:
            baseline=Path(temp)/'baseline.json'
            baseline.write_text(json.dumps({'schema_version':2,'probe_passed':True,
                                            'mean_reasoning_tokens_per_episode':500,
                                            'mean_tool_requests':10}),encoding='utf-8')
            args=m.parser().parse_args(['--token','test','--output',str(Path(temp)/'batch'),
                                        '--process-baseline',str(baseline)])
            FullCatalog.created=0
            with patch.object(m,'StudioHTTP',FullCatalog):self.assertEqual(m.run(args),0)
            summary=json.loads((Path(args.output)/'summary.json').read_text())
            self.assertEqual([r['task'] for r in summary['tasks']], list(formal_tasks))
            self.assertEqual(summary['scientific_correct_count'], 50)
            self.assertEqual(summary['complete_task_success_count'], 50)

    def test_runner_rejects_legacy_process_baseline_before_dispatch(self):
        with tempfile.TemporaryDirectory() as temp:
            baseline = Path(temp) / 'legacy-baseline.json'
            baseline.write_text(json.dumps({'probe_passed': True, 'mean_reasoning_tokens': 500,
                                            'mean_tool_requests': 10}), encoding='utf-8')
            args = m.parser().parse_args(['--token', 'test', '--task', 'gravity',
                                          '--output', str(Path(temp) / 'batch'),
                                          '--process-baseline', str(baseline)])
            FakeStudio.created = 0
            with patch.object(m, 'StudioHTTP', FakeStudio):
                with self.assertRaisesRegex(ValueError, 'legacy process-health baseline'):
                    m.run(args)
            self.assertEqual(FakeStudio.created, 0)

    def test_resume_rejects_each_bound_identity_change_before_create(self):
        import copy
        for field in ('version','source','assets','model','contract'):
            with self.subTest(field=field), tempfile.TemporaryDirectory() as temp:
                args=m.parser().parse_args(['--token','test','--task','gravity','--output',str(Path(temp)/'batch'),'--anchor-probe'])
                FakeStudio.created=0;FakeStudio.results=['failed']
                with patch.object(m,'StudioHTTP',FakeStudio):
                    self.assertEqual(m.run(args),0)
                    identity=FakeStudio().identity(['gravity'],'L1',None)
                    if field=='version':identity['tasks']['gravity']['version']='2.0'
                    elif field=='contract':identity['tasks']['gravity']['request_contract_sha256']='changed'
                    elif field=='model':identity['model_settings']['reasoning_effort']='high'
                    else:identity['runtime'][field+'_sha256']='changed'
                    identity['sha256']=m.fingerprint({k:v for k,v in identity.items() if k!='sha256'})
                    args.resume=True
                    with patch.object(FakeStudio,'identity',return_value=identity):
                        with self.assertRaisesRegex(RuntimeError,'benchmark_identity'):m.run(args)
                    self.assertEqual(FakeStudio.created,1)

    def test_summary_keeps_science_separate_from_execution_and_unknown(self):
        row=m.compact_row('one',{},dict(status='failed',valid=True,passed=False,
            outcome=dict(scientific_result_correct=True,complete_task_success=False,budget_compliant=False)),[])
        self.assertTrue(row['scientific_result_correct'])
        self.assertFalse(row['complete_task_success'])
        self.assertFalse(row['budget_compliant'])
        missing=m.compact_row('one',{},dict(status='infra_error',valid=False,passed=False),[])
        self.assertIsNone(missing['scientific_result_correct'])
        self.assertIsNone(missing['complete_task_success'])

    def test_default_refuses_formal_task_missing_from_enabled_catalog(self):
        with tempfile.TemporaryDirectory() as temp:
            args=m.parser().parse_args(['--token','test','--output',str(Path(temp)/'batch'),'--anchor-probe'])
            catalog=FakeStudio().catalog()
            catalog['tasks'] = [{'id': task} for task in m.formal_task_ids() if task != 'gravity']
            with patch.object(m,'StudioHTTP',FakeStudio),patch.object(FakeStudio,'catalog',return_value=catalog):
                with self.assertRaisesRegex(RuntimeError,'missing tasks: gravity'):m.run(args)
            self.assertFalse(Path(args.output).exists())

    def test_tampered_result_identity_aborts_and_is_never_retried(self):
        with tempfile.TemporaryDirectory() as temp:
            args=m.parser().parse_args(['--token','test','--task','gravity','--output',str(Path(temp)/'batch'),'--anchor-probe'])
            FakeStudio.created=0
            with patch.object(m,'StudioHTTP',FakeStudio),patch.object(FakeStudio,'evaluation',return_value={'status':'passed','valid':True,'passed':True}):
                with self.assertRaises(m.IdentityMismatch):m.run(args)
            self.assertEqual(FakeStudio.created,1)

    def test_explicit_subset_does_not_run_default_tasks_and_resume_binds_subset(self):
        with tempfile.TemporaryDirectory() as temp:
            args=m.parser().parse_args(['--token','test','--task','gravity','--output',str(Path(temp)/'batch'),'--task','gravity','--task','gravity','--anchor-probe'])
            FakeStudio.created=0
            FakeStudio.results=['failed']
            with patch.object(m,'StudioHTTP',FakeStudio):
                self.assertEqual(m.run(args),0)
                self.assertEqual(FakeStudio.created,1)
                config=json.loads((Path(args.output)/'batch-config.json').read_text())
                self.assertEqual(config['tasks'],['gravity'])
                args.resume=True
                args.task=['circuit']
                with patch.object(FakeStudio, 'enabled_tasks', ('gravity', 'circuit')):
                    with self.assertRaisesRegex(RuntimeError,'Resume configuration mismatch: tasks'):
                        m.run(args)

    def test_service_loss_preserves_partial_events(self):
        from unittest.mock import Mock
        client=Mock()
        recorded={'seq':1,'type':'model_request'}
        client.events.side_effect=[{'events':[recorded],'busy':True},m.SessionGone('gone')]
        client.evaluation.return_value=None
        with patch.object(m.time,'sleep'), self.assertRaises(m.SessionGone) as failure:
            m.wait_episode(client,'same-session',60,1)
        self.assertEqual(failure.exception.events,[recorded])

    def test_interface_failure_and_unknown_infra_never_restart_episode(self):
        for status, category in [('failed', 'model_interface'), ('infra_error', None), ('failed', 'model_capability')]:
            with self.subTest(category=category), tempfile.TemporaryDirectory() as temp:
                args=m.parser().parse_args(['--token','test','--task','gravity','--output',str(Path(temp)/'batch'),'--anchor-probe'])
                FakeStudio.created=0
                FakeStudio.results=[dict(status=status, failure_class=category, valid=False, passed=False)]
                with patch.object(m,'StudioHTTP',FakeStudio):
                    m.run(args)
                self.assertEqual(FakeStudio.created,1)

    def test_unlimited_retries_rejected(self):
        args=m.parser().parse_args(['--max-attempts','0'])
        with self.assertRaises(ValueError):
            m.run(args)

    def test_reconnect_exhaustion_never_creates_replacement(self):
        from unittest.mock import Mock
        client=Mock()
        client.events.side_effect=OSError('offline')
        with patch.object(m.time,'sleep'), self.assertRaises(m.ReconnectExhausted):
            m.wait_episode(client,'same-session',60,1,reconnect_retries=2)
        self.assertEqual(client.events.call_count,3)
        client.create.assert_not_called()

    def test_resume_policy_change_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            args=m.parser().parse_args(['--token','test','--task','gravity','--output',str(Path(temp)/'batch'),'--anchor-probe'])
            FakeStudio.results=['failed']
            with patch.object(m,'StudioHTTP',FakeStudio):
                m.run(args)
                args.resume=True
                args.max_attempts=4
                with self.assertRaisesRegex(RuntimeError,'retry_policy'):
                    m.run(args)

    def test_retry_and_resume_keep_scientific_failure(self):
        with tempfile.TemporaryDirectory() as temp:
            args=m.parser().parse_args(['--token','test','--task','gravity','--output',str(Path(temp)/'batch'),'--anchor-probe'])
            FakeStudio.created=0
            FakeStudio.results=['infra_error','failed']
            with patch.object(m,'StudioHTTP',FakeStudio), patch.object(m.time,'sleep'):
                self.assertEqual(m.run(args),0)
                self.assertEqual(FakeStudio.created,2)
                self.assertTrue((Path(args.output)/'gravity/attempt-000001/result.json').exists())
                args.resume=True
                self.assertEqual(m.run(args),0)
                self.assertEqual(FakeStudio.created,2)
    def test_limit_never_reports_complete(self):
        with tempfile.TemporaryDirectory() as temp:
            args=m.parser().parse_args(['--token','test','--task','gravity','--output',str(Path(temp)/'batch'),'--max-attempts','1','--anchor-probe'])
            FakeStudio.results=['infra_error']
            with patch.object(m,'StudioHTTP',FakeStudio):
                self.assertEqual(m.run(args),2)
    def test_poll_disconnect_and_release_before_result(self):
        from unittest.mock import Mock
        client=Mock()
        client.events.side_effect=[OSError('offline'),{'events':[{'seq':1,'type':'status','terminal':True}], 'busy':True},{'events':[], 'busy':False}]
        client.evaluation.return_value={'status':'passed'}
        with patch.object(m.time,'sleep'):
            events,result=m.wait_episode(client,'same-session',60,1)
        self.assertEqual(result['status'],'passed')
        self.assertEqual(client.evaluation.call_count,1)
        self.assertEqual(len(events),1)
        client.create.assert_not_called()

if __name__=='__main__': unittest.main()
