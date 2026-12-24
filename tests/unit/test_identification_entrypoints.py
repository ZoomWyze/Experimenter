"""Bind the actual PowerShell wrappers with external commands replaced by stubs."""
import json,shutil,subprocess,tempfile,unittest
from pathlib import Path
from tools.evaluation.audit_identification_result_only import tasks
ROOT=Path(__file__).resolve().parents[2]

class IdentificationEntrypointTests(unittest.TestCase):
    def test_wrappers_forward_every_registered_identification_and_level(self):
        shell=shutil.which('pwsh') or shutil.which('powershell')
        if not shell:self.skipTest('PowerShell unavailable')
        ledger=[]
        for task in tasks():
            for level in task.metadata['difficulties']:
                for wrapper,kind in [('scripts/run_robot_free_local.ps1','wsl'),('tools/evaluation/run_studio_benchmark.ps1','studio')]:
                    with self.subTest(task=task.id,level=level,wrapper=wrapper),tempfile.TemporaryDirectory() as tmp:
                        tmp=Path(tmp);capture=tmp/'args.json';candidate=tmp/'candidate.py';candidate.write_text('def solve(lab): pass\n')
                        quote=lambda v:"'"+str(v).replace("'","''")+"'"
                        source='$global:LASTEXITCODE=0\n$capturePath='+quote(capture)+'\n'
                        if kind=='wsl':
                            source+="function wsl.exe { if ($args -contains 'wslpath') { '/mnt/c/stub/candidate.py' } else { ConvertTo-Json -InputObject @($args) | Set-Content -LiteralPath $capturePath -Encoding utf8 }; $global:LASTEXITCODE=0 }\n"
                            params='-Candidate '+quote(candidate)
                        else:
                            source+='function python { ConvertTo-Json -InputObject @($args) | Set-Content -LiteralPath $capturePath -Encoding utf8; $global:LASTEXITCODE=0 }\n'
                            params='-Token stub-dummy-token'
                        source+='& '+quote(ROOT/wrapper)+' '+params+' -Task '+quote(task.id)+' -Difficulty '+quote(level)+'\n'
                        harness=tmp/'harness.ps1';harness.write_text(source,encoding='utf8')
                        r=subprocess.run([shell,'-NoLogo','-NoProfile','-File',str(harness)],capture_output=True,text=True,encoding='utf8',errors='replace',timeout=30)
                        self.assertEqual(r.returncode,0,r.stderr)
                        args=json.loads(capture.read_text(encoding='utf-8-sig'))
                        self.assertEqual(args[args.index('--difficulty')+1],level)
                        self.assertEqual(args[args.index('--task')+1],task.id)
                        ledger.append(dict(task=task.id,difficulty=level,wrapper=wrapper))
        self.assertEqual(len(ledger),224)
        self.coverage=ledger
