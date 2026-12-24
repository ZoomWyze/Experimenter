"""Preflight identity and transport boundaries, without a model provider."""
import base64,copy,hashlib,io,json,os,tempfile,unittest
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from PIL import Image,PngImagePlugin
from phybench.agent.openai_responses import OpenAIConfig,ResponsesHTTPClient,image_message
from phybench.studio.agent import StudioAgent,build_request_contract,model_visible
from phybench.studio.benchmark_identity import build_identity,for_task,model_settings
from phybench.studio.catalog import get_task_config

class FormalBenchmarkIdentityTests(unittest.TestCase):
    def test_reader_settings_change_identity_and_effective_contract(self):
        with patch('phybench.studio.benchmark_identity.capture_provenance',return_value={'source_sha256':'s','assets_sha256':'a'}):
            identities=[build_identity(['titration'],'L3',self.client(**kw)) for kw in (
                {},{'supports_json_schema':True},{'visual_reader_max_output_tokens':12000},
                {'visual_reader_reasoning_effort':'low'})]
        self.assertEqual(len({x['sha256'] for x in identities}),4)
        self.assertEqual(len({x['tasks']['titration']['request_contract_sha256'] for x in identities}),4)

    def client(self,**kw):
        return ResponsesHTTPClient(OpenAIConfig(base_url='https://example.invalid/v1',api_key='never-publish',model='test-model',**kw))

    def test_identity_includes_actual_model_configuration_and_no_credentials(self):
        provenance=dict(source_sha256='source',assets_sha256='assets',image_digest='image',dependencies={'numpy':'1'})
        with patch('phybench.studio.benchmark_identity.capture_provenance',return_value=provenance):
            a=build_identity(['titration'],'L4',self.client())
            b=build_identity(['titration'],'L4',self.client(reasoning_effort='high'))
        self.assertNotEqual(a['sha256'],b['sha256'])
        self.assertEqual(a['runtime'],provenance)
        self.assertIn('version',a['tasks']['titration'])
        self.assertNotIn('never-publish',json.dumps(a))
        self.assertNotIn('https://example',json.dumps(a))

    def test_sampling_and_exact_revision_are_part_of_identity(self):
        with patch('phybench.studio.benchmark_identity.capture_provenance',return_value={'source_sha256':'s','assets_sha256':'a'}):
            base=build_identity(['titration'],'L3',self.client(model_revision='snapshot-a'))
            changed_temp=build_identity(['titration'],'L3',self.client(model_revision='snapshot-a',temperature=0.1))
            changed_seed=build_identity(['titration'],'L3',self.client(model_revision='snapshot-a',api_seed=41))
            changed_rev=build_identity(['titration'],'L3',self.client(model_revision='snapshot-b'))
        self.assertEqual(base['model_settings']['temperature'],0.0)
        self.assertEqual(base['model_settings']['top_p'],1.0)
        self.assertIsNone(base['model_settings']['api_seed'])
        self.assertEqual(base['model_settings']['model_revision'],'snapshot-a')
        self.assertEqual(len({base['sha256'],changed_temp['sha256'],changed_seed['sha256'],changed_rev['sha256']}),4)

    def test_gpt6sol_medium_identity_omits_sampling_fields(self):
        with patch('phybench.studio.benchmark_identity.capture_provenance',return_value={'source_sha256':'s','assets_sha256':'a'}):
            client=ResponsesHTTPClient(OpenAIConfig(base_url='https://example.invalid/v1',api_key='test',
                model='gpt-6-sol',reasoning_effort='medium',temperature=0.0,top_p=1.0,model_revision='gpt-6-sol'))
            identity=build_identity(['titration'],'L3',client)
            contract=build_request_contract(get_task_config('titration'),client,max_rounds=50)
        self.assertNotIn('temperature',identity['model_settings'])
        self.assertNotIn('top_p',identity['model_settings'])
        self.assertEqual(identity['model_settings']['reasoning_effort'],'medium')
        self.assertNotIn('temperature',contract['sampling'])
        self.assertNotIn('top_p',contract['sampling'])

    def test_current_tasks_bind_condition_protocol_in_identity(self):
        from phybench.tasks import BUILTIN_TASKS
        task_ids=list(BUILTIN_TASKS.ids())
        with patch('phybench.studio.benchmark_identity.capture_provenance',return_value={'source_sha256':'s','assets_sha256':'a'}):
            identity=build_identity(task_ids,'L1',self.client())
        for task_id in task_ids:
            with self.subTest(task=task_id):
                self.assertEqual(identity['tasks'][task_id]['condition_protocol'],'law-observation-2x2-v1')

    def test_preflight_contract_matches_actual_agent_contract(self):
        client=self.client(); task=get_task_config('titration')
        agent=object.__new__(StudioAgent);agent.client=client;agent.task=task
        agent.session_mode='benchmark';agent.max_rounds=50;agent.max_model_images=0
        self.assertEqual(agent.request_contract(),build_request_contract(task,client,max_rounds=50,max_model_images=0))

    def test_guarded_create_rejects_changed_identity_before_scene_or_lab(self):
        with patch.dict(os.environ, {'PHYBENCH_STUDIO_ACCESS_TOKEN': 'unit-test-token-' + 'x' * 32}):
            from phybench.studio import server
        manager=server.SessionManager.__new__(server.SessionManager)
        client=self.client()
        manager.base_config=client.config;manager.allowed_models=('test-model',)
        with patch.object(manager,'client_for_model',return_value=client),patch.object(server,'_recover_stale_scene'),patch.object(server,'get_robot_free_plugin') as factory:
            with patch('phybench.studio.benchmark_identity.capture_provenance',return_value=dict(source_sha256='s',assets_sha256='a')):
                expected=copy.deepcopy(for_task(build_identity(['titration'],'L4',client),'titration'))
                expected['runtime']['source_sha256']='old'
                with self.assertRaisesRegex(ValueError,'identity changed'):
                    manager._create('titration',1000,'L4','test-model','benchmark',expected)
            factory.assert_not_called()

    def test_captured_image_metadata_and_paths_do_not_reach_model(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder); path=root/'seed-61-L4-hidden-answer.png'
            pnginfo=PngImagePlugin.PngInfo();pnginfo.add_text('hidden_truth','L4 answer=1234')
            original=Image.new('RGB',(40,30),(30,70,100));original.save(path,pnginfo=pnginfo)
            source=path.read_bytes();selected=[]
            message=image_message({'observation':{'image_path':str(path),'camera':'overview'}},allowed_root=root,selected_images=selected)
            wire=json.dumps(message)
            self.assertNotIn(path.name,wire)
            raw=base64.b64decode(message['content'][1]['image_url'].split(',')[1])
            self.assertNotIn(b'hidden_truth',raw);self.assertNotIn(b'L4 answer',raw)
            with Image.open(io.BytesIO(raw)) as sent:
                self.assertEqual(sent.tobytes(),original.tobytes())
                self.assertFalse(sent.info)
            self.assertEqual(path.read_bytes(),source)
            self.assertEqual(selected[0]['image_sha256'],hashlib.sha256(source).hexdigest())
            self.assertEqual(selected[0]['delivered_image_sha256'],hashlib.sha256(raw).hexdigest())

    def test_internal_exception_and_timing_are_audit_only(self):
        agent=object.__new__(StudioAgent);agent.task=SimpleNamespace(tools=[{'name':'probe'}]);events=[]
        def fail():raise RuntimeError('D:/hidden/L4/seed61 truth=123')
        agent.lab=SimpleNamespace(probe=fail);agent.emit=lambda *args:events.append(args)
        result=agent._invoke('probe',{})
        self.assertNotIn('truth',json.dumps(result));self.assertNotIn('L4',json.dumps(result))
        self.assertIn('truth',json.dumps(events))
        self.assertEqual(model_visible({'duration_ms':2,'observation':{'duration_ms':3,'value':4}},Path('/run')),
                         {'observation':{'value':4}})

    def test_identity_change_prevents_the_next_model_request(self):
        agent=object.__new__(StudioAgent)
        agent.task=get_task_config('titration');agent.lab=SimpleNamespace(difficulty='L4')
        agent.client=self.client();agent.visual_reader=SimpleNamespace(consume=lambda *a,**kw:self.fail('reader called after identity change'))
        agent.benchmark_identity={'stale':True}
        with patch('phybench.studio.benchmark_identity.capture_provenance',return_value=dict(source_sha256='s',assets_sha256='a')):
            with self.assertRaisesRegex(RuntimeError,'identity changed'):
                agent._request_model(tools=[])

    def test_enrollment_boundaries_separate_unresolvable_outside_specimens(self):
        from phybench.tasks.powder_lattice_identification.model import specimen_admitted as powder
        from phybench.tasks.titration.model import specimen_admitted as acid,AcidComposition
        self.assertTrue(powder(.4,.4,'P',0))
        self.assertFalse(powder(.4,.400004,'P',0))
        self.assertTrue(acid(AcidComposition('strong_weak_mixture',strong_acid_M=.04,weak_acid_M=.02,weak_pka=7)))
        self.assertFalse(acid(AcidComposition('strong_weak_mixture',strong_acid_M=.04,weak_acid_M=.000001,weak_pka=7)))
