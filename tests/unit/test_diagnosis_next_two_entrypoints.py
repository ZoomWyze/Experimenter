"""Offline real runner, Studio construction, wrappers, and display/asset checks."""
import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import shutil
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from phybench.tasks import get_task

TASKS=('gas_seal_diagnosis','venturi_meter_fault_diagnosis')

class DiagnosisEntrypointTests(unittest.TestCase):
    def test_registered_runner_and_dashboard(self):
        from phybench.robot_free.runner import run_episode
        for task in TASKS:
            with tempfile.TemporaryDirectory() as directory,contextlib.redirect_stdout(io.StringIO()):
                out=Path(directory)
                result=run_episode(task_id=task,seed=31,difficulty='L4',output_dir=out)
                self.assertTrue(result['passed'],result['reason'])
                self.assertEqual(result['version'],get_task(task).metadata['version'])
                self.assertIsNone(result['outcome']['evidence_sufficient'])
                for file in ('result.json','full_result.json','transcript.jsonl','dashboard.html'):
                    self.assertTrue((out/file).is_file())
                page=(out/'dashboard.html').read_text(encoding='utf8')
                self.assertNotIn('evidence sufficient: False',page)

    def test_studio_constructs_blind_four_level_sessions_without_remote_calls(self):
        with patch.dict(os.environ,{'PHYBENCH_STUDIO_ACCESS_TOKEN':'local-test-'+'x'*32}):
            from phybench.studio import server
        manager=server.SessionManager.__new__(server.SessionManager)
        manager.sessions,manager.lock={},threading.RLock()
        manager.client=SimpleNamespace(config=SimpleNamespace(model='offline-test',max_model_images=0))
        manager.base_config=manager.client.config;manager.allowed_models=('offline-test',)
        with tempfile.TemporaryDirectory() as directory,patch.object(server,'RUN_ROOT',Path(directory)), \
                patch.object(server,'_recover_stale_scene'),patch.object(server.Session,'switch_scene'):
            from phybench.tasks import get_task
            for task in TASKS:
                sessions=[manager.create(task,31,level,session_mode='interactive') for level in get_task(task).metadata['difficulties']]
                contracts=[json.dumps(s.agent.request_contract(),sort_keys=True) for s in sessions]
                self.assertEqual(len(set(contracts)),1)
                self.assertTrue(all(s.lab.visual_only for s in sessions))

    def test_powershell_l4_binding_and_argument_forwarding_without_wsl(self):
        # Evaluate the wrapper in a child PowerShell with a local wsl.exe function.
        # This exercises actual parameter binding and forwarding, never WSL/network.
        source=Path('scripts/run_robot_free_local.ps1').resolve()
        with tempfile.TemporaryDirectory() as directory:
            out=Path(directory)/'calls.jsonl';candidate=Path(directory)/'candidate.py'
            candidate.write_text('pass\n',encoding='utf8')
            def quote(path):
                value = str(path)
                if os.name != "nt" and shutil.which("wslpath"):
                    value = subprocess.check_output(["wslpath", "-w", value], text=True).strip()
                return "'" + value.replace("'", "''") + "'"
            script=Path(directory)/'stub.ps1'
            script.write_text("[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new()\nfunction global:wsl.exe {\n"
                f"  ConvertTo-Json -Compress -InputObject @($args) | Add-Content -Encoding UTF8 -LiteralPath {quote(out)}\n"
                "  $global:LASTEXITCODE = 0\n"
                "  if ($args -contains 'wslpath') { Write-Output '/stub/candidate.py' }\n}\n"
                f"& {quote(source)} -Task gas_seal_diagnosis -Candidate {quote(candidate)} -Difficulty L4 -Seed 31\n",encoding='utf-8-sig')
            script_path = str(script)
            if os.name != 'nt' and shutil.which('wslpath'):
                script_path = subprocess.check_output(['wslpath', '-w', script_path], text=True).strip()
            completed=subprocess.run(['powershell.exe','-NoProfile','-ExecutionPolicy','Bypass','-File',script_path],capture_output=True,text=True,encoding='utf8',errors='replace')
            self.assertEqual(completed.returncode,0,completed.stdout+completed.stderr)
            calls=[json.loads(row) for row in out.read_text(encoding='utf-8-sig').splitlines()]
            args=calls[-1]
            self.assertEqual(args[args.index('--difficulty')+1],'L4')
            self.assertEqual(args[args.index('--task')+1],'gas_seal_diagnosis')
            self.assertIn('scripts/run_robot_free_local.sh',args)
        shell=Path('scripts/run_robot_free_local.sh').read_text()
        self.assertIn('"$@"',shell)

    def test_asset_dependencies_and_event_to_scene_mapping(self):
        from pxr import Usd,UsdUtils
        from phybench.tasks import get_task
        import importlib
        for task in TASKS:
            source=Path(get_task(task).stage_path)
            with tempfile.TemporaryDirectory() as directory:
                mirrored=Path(directory)/task
                shutil.copytree(source.parents[1],mirrored)
                path=mirrored/'layouts'/source.name
                self.assertIsNotNone(Usd.Stage.Open(str(path)))
                layers,assets,unresolved=UsdUtils.ComputeAllDependencies(str(path))
                # OmniGlass is an Isaac built-in MDL; CPU OpenUSD cannot resolve it.
                # Local USD/textures must resolve. This does not verify RTX material rendering.
                self.assertTrue(set(unresolved).issubset({'OmniGlass.mdl'}),(task,unresolved))
            api=importlib.import_module('phybench.tasks.'+task+'.robot_free')
            with tempfile.TemporaryDirectory() as directory:
                lab=api.create_visual_lab(seed=0,output_dir=directory,difficulty='L4')
                response=lab.wait(0) if task==TASKS[0] else lab.acquire()
                state=lab.scene_state()
                self.assertEqual(state['instrument_records'],list(lab._latest.values()))
                self.assertTrue(response['success'])

if __name__=='__main__':unittest.main()
