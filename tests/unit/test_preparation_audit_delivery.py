"""Verify real PowerShell binding/forwarding without invoking WSL or a model."""
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[2]
PREPARATION_TASKS=('protein_working_solution_prep','spectral_mixture_prep',
                   'acid_base_liquid_liquid_extraction','batch_distillation_prep',
                   'column_chromatography_prep','enzyme_fractionation_prep',
                   'isopentyl_acetate_prep','recrystallization_prep','buffer_prep')


class PreparationAuditDeliveryTests(unittest.TestCase):
    def run_wrapper(self, wrapper, level, kind):
        shell=shutil.which('pwsh') or shutil.which('powershell')
        if not shell:self.skipTest('PowerShell unavailable')
        with tempfile.TemporaryDirectory() as tmp:
            tmp=Path(tmp)
            capture=tmp/'forwarded.json'
            candidate=tmp/'candidate.py';candidate.write_text('def solve(lab): pass\n')
            quote=lambda value:"'"+str(value).replace("'","''")+"'"
            prefix=f"$capturePath = {quote(capture)}\n$global:LASTEXITCODE=0\n"
            if kind=='wsl':
                prefix+='''function wsl.exe {
    if ($args -contains 'wslpath') { '/mnt/c/audit/candidate.py' }
    else { ConvertTo-Json -InputObject @($args) | Set-Content -LiteralPath $capturePath -Encoding utf8 }
    $global:LASTEXITCODE=0
}
'''
                parameters=f'-Task protein_working_solution_prep -Candidate {quote(candidate)}'
            else:
                prefix+='''function python {
    ConvertTo-Json -InputObject @($args) | Set-Content -LiteralPath $capturePath -Encoding utf8
    $global:LASTEXITCODE=0
}
'''
                parameters='-Token audit-dummy-token -Task protein_working_solution_prep,spectral_mixture_prep'
            harness=tmp/'harness.ps1'
            harness.write_text(prefix+f'& {quote(ROOT/wrapper)} {parameters} -Difficulty {quote(level)}\n',encoding='utf8')
            result=subprocess.run([shell,'-NoLogo','-NoProfile','-File',str(harness)],capture_output=True,text=True,
                                  encoding='utf8',errors='replace',timeout=30)
            return result,json.loads(capture.read_text(encoding='utf-8-sig')) if capture.exists() else None

    def test_local_powershell_accepts_l4_and_forwards_without_launching_wsl(self):
        result,args=self.run_wrapper('scripts/run_robot_free_local.ps1','L4','wsl')
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(args[args.index('--difficulty')+1],'L4')
        self.assertEqual(args[args.index('--task')+1],'protein_working_solution_prep')

    def test_studio_powershell_accepts_l4_and_forwards_selected_tasks(self):
        result,args=self.run_wrapper('tools/evaluation/run_studio_benchmark.ps1','L4','studio')
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(args[args.index('--difficulty')+1],'L4')
        self.assertEqual([args[i+1] for i,value in enumerate(args) if value=='--task'],
                         ['protein_working_solution_prep','spectral_mixture_prep'])

    def test_invalid_level_is_rejected_before_either_external_command(self):
        for wrapper,kind in [('scripts/run_robot_free_local.ps1','wsl'),
                             ('tools/evaluation/run_studio_benchmark.ps1','studio')]:
            result,args=self.run_wrapper(wrapper,'L5',kind)
            self.assertIsNone(args)
            self.assertIn('L5',result.stderr)

    def test_current_preparation_contracts_match_sources_and_result_only_semantics(self):
        from tools.evaluation.freeze_result_only_contracts import build_contract
        for task in PREPARATION_TASKS:
            snapshot=ROOT/'docs/scientific-contracts'/f'{task}.json'
            if not snapshot.exists():
                self.skipTest('local contract snapshots are not published; generate them with the freezer')
            actual=json.loads(snapshot.read_text(encoding='utf8'))
            self.assertEqual(actual,build_contract(task))
            self.assertNotIn('evidence_gates',actual)
            self.assertEqual(actual['implemented_levels'],['L1','L2','L3','L4'])
            self.assertFalse(actual['final_result_acceptance']['diagnostics_affect_success'])
