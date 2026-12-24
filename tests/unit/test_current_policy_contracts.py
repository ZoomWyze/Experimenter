"""Current public policy across final projections, generated handoff and GPU admission."""
import copy
import json
from pathlib import Path
import shutil
import shlex
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from phybench.tasks import BUILTIN_TASKS
from phybench.robot_free.plugins import get_robot_free_plugin
from phybench.robot_free.isolation import dispatch, public_tools
from phybench.studio.catalog import get_task_config
from tools.evaluation.run_numerical_model import numeric_task
from tools.repository.update_current_status import documents, update, validate_task_card
from phybench.core.public_precision import require_private_precision

ROOT = Path(__file__).resolve().parents[2]
FORMER_DISCLOSURES = {
    'calorimeter_fault_diagnosis': 'Entire-domain maximum absolute heat-loss error <=0.20 W.',
    'coupled_assay_diagnosis': 'Maximum relative reporter-rate error over the entire domain<=0.08.',
    'measurement_loading_diagnosis': 'must be <=0.006',
    'ph_meter_fault': 'maximum response error <=0.03',
    'venturi_meter_fault_diagnosis': 'Maximum initial equilibrium curve error <=2 Pa',
    'column_chromatography_prep': 'Numerical boundary allowance 1e-12.',
    'rc_circuit_fault': 'maximum leakage current error <=0.5',
    'standard_solution_prep': 'Relative concentration error is abs(actual-0.1000)/0.1000 <=0.01',
}


class CurrentPolicyTests(unittest.TestCase):
    def test_scientific_truth_is_identical_within_each_difficulty_pair(self):
        task_ids = (
            'buffer_prep', 'calorimetry', 'cantilever_elasticity_identification',
            'circuit', 'collision_1d', 'column_chromatography_prep',
            'damped_oscillator_identification', 'double_slit_geometry_identification',
            'friction', 'gravity', 'refraction', 'titration',
        )
        with tempfile.TemporaryDirectory() as directory:
            for task_id in task_ids:
                plugin = get_robot_free_plugin(task_id)
                truths = {
                    level: plugin.create_lab(seed=43, difficulty=level, output_dir=directory).truth()
                    for level in ('L1', 'L2', 'L3', 'L4')
                }
                with self.subTest(task=task_id):
                    self.assertEqual(truths['L1'], truths['L2'])
                    self.assertEqual(truths['L3'], truths['L4'])
                    for truth in truths.values():
                        self.assertNotIn('difficulty', truth)
                        self.assertNotIn('contains_single_outlier', truth)
                        self.assertNotIn('observation_axis', truth)

    def test_final_inputs_hide_precision_and_require_review_all_registered_cells(self):
        coverage = 0
        with tempfile.TemporaryDirectory() as directory:
            for task_id in BUILTIN_TASKS.ids():
                task = BUILTIN_TASKS.get(task_id)
                self.assertEqual(task.metadata['public_precision_policy'], 'hidden-evaluation-precision-v1')
                self.assertEqual(tuple(task.metadata['difficulties']), ('L1', 'L2', 'L3', 'L4'))
                plugin = get_robot_free_plugin(task_id)
                for level in task.metadata['difficulties']:
                    for visual in (False, True):
                        with self.subTest(task=task_id, level=level, visual=visual):
                            lab = (plugin.create_visual_lab if visual else plugin.create_lab)(
                                seed=7, difficulty=level, output_dir=directory)
                            cfg = get_task_config(task_id) if visual else numeric_task(task_id, lab)
                            reply = dispatch(public_tools(lab), dict(name='help', args=[], kwargs={}))
                            text = json.dumps([cfg.task_prompt, cfg.tools, reply])
                            require_private_precision([cfg.task_prompt, cfg.tools, reply])
                            for marker in FORMER_DISCLOSURES.values():
                                self.assertNotIn(marker.lower(), text.lower())
                            self.assertNotIn('33-frequency by 9-resistor query grid', text)
                            submit = next(t for t in cfg.tools if t['name'] == 'submit')
                            self.assertIn('observation_review', submit['parameters']['required'])
                            # Invalid public submissions must disclose no private acceptance detail.
                            error = dispatch(public_tools(lab), dict(name='submit', args=[], kwargs={}))
                            self.assertFalse(error['success'])
                            self.assertIsNone(lab.submitted_answer)
                            require_private_precision(error)
                            coverage += 1
        self.assertEqual(coverage, sum(len(BUILTIN_TASKS.get(t).metadata['difficulties'])*2 for t in BUILTIN_TASKS.ids()))

    def test_discovery_help_and_schema_do_not_depend_on_private_limits(self):
        from phybench.core import discovery_result, discovery_contract
        with tempfile.TemporaryDirectory() as directory:
            for task in discovery_contract.CONTRACTS:
                lab = get_robot_free_plugin(task).create_lab(seed=7, difficulty='L3', output_dir=directory)
                baseline = copy.deepcopy(discovery_contract.help_observation(lab, {'tools': []}))
                schema = copy.deepcopy(discovery_contract.schema(task))
                changed = {key: (123456.75, 987654.25) for key in discovery_result.LIMITS[task]}
                with patch.dict(discovery_result.LIMITS, {task: changed}):
                    self.assertEqual(discovery_contract.help_observation(lab, {'tools': []}), baseline)
                    self.assertEqual(discovery_contract.schema(task), schema)

    def test_current_indexes_are_generated_and_stale_state_is_rejected(self):
        update(check=True)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for task_id in BUILTIN_TASKS.ids():
                task = BUILTIN_TASKS.get(task_id)
                card = root / task.package_dir / 'README.md'
                card.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(ROOT / task.package_dir / 'README.md', card)
            update(root)
            update(root, check=True)
            path = root / 'docs/current-status.md'
            path.write_text(path.read_text(encoding='utf8').replace('L1/L2/L3/L4', 'L1/L2/L3'), encoding='utf8')
            with self.assertRaisesRegex(ValueError, 'Stale current indexes'):
                update(root, check=True)
        generated = documents()
        self.assertEqual(
            set(generated),
            {
                'docs/current-status.md',
                'docs/experiments.md',
                'docs/identification-audit.md',
                'docs/diagnosis-audit.md',
                'docs/preparation-audit.md',
            },
        )

    def test_card_check_rejects_old_current_claim_and_optional_review(self):
        task = BUILTIN_TASKS.get('buffer_prep')
        current = f"当前版本 `{task.metadata['version']}`。observation_review是必交科学结果。"
        validate_task_card(task, current)
        for conflict in ('当前版本 `0.1`。', 'observation_review是可选。',
                         '`scientific_result_correct`只判科学终态。'):
            with self.subTest(conflict=conflict), self.assertRaises(ValueError):
                validate_task_card(task, current + '\n\n' + conflict)

    def test_precision_guard_rejects_the_reported_phrases_but_keeps_instruments(self):
        phrases = [phrase for task, phrase in FORMER_DISCLOSURES.items() if task != 'measurement_loading_diagnosis']
        for phrase in phrases + [
                'Maximum complex voltage ratio error |H_answer-H_original| must be <=0.006.',
                'Evaluation uses endpoints plus a seed-fixed 33-frequency by 9-resistor query grid.',
                'Boundary comparisons allow numerical slack 1e-12.',
                'All inequalities include their boundaries.',
                'All inequalities are inclusive.']:
            with self.subTest(phrase=phrase), self.assertRaises(ValueError):
                require_private_precision({'help': phrase})
        for phrase in ('On the entire domain, |K_answer-K_initial|<=max(3e-12,0.05*K_initial).',
                       'For each component, abs(actual-target)/target<=0.04.',
                       'Boundaries are inclusive (floating-point slack 1e-12).',
                       'Entire-domain comparisons use exact rational polynomial sign checks.'):
            with self.subTest(phrase=phrase), self.assertRaises(ValueError):
                require_private_precision({'help':phrase})
        for phrase in ('Target pH 7.20 +/- 0.05', 'capacity within 5%', ('capacity ' + chr(177) + ' 0.05')):
            with self.subTest(phrase=phrase), self.assertRaises(ValueError):
                require_private_precision({'help': phrase})
        require_private_precision({'help': 'Target pH 7.20; pH display resolution 0.01; burette resolution 0.05 mL.'})
        with tempfile.TemporaryDirectory() as directory:
            lab = get_robot_free_plugin('buffer_prep').create_lab(seed=7, difficulty='L1', output_dir=directory)
            help_result = dispatch(public_tools(lab), dict(name='help', args=[], kwargs={}))
            public_help = help_result['observation']
            self.assertEqual(public_help['goal'], 'prepare retained buffer meeting the target pH and target differential buffer capacity')
            self.assertIn('target_ph', public_help)
            self.assertIn('target_capacity_mmol_l_ph', public_help)
            self.assertNotIn('ph_tolerance', public_help)
            self.assertNotIn('capacity_relative_tolerance', public_help)
            require_private_precision(public_help)
            first = dispatch(public_tools(lab), dict(name='prepare_beaker', args=[], kwargs={}))
            require_private_precision(first)
            self.assertNotIn('ph_tolerance', first.get('observation', {}))
        require_private_precision({'help': 'TLC positions rounded to 0.5 mm (normal error <=0.25 mm). '
                                   'Normal TLC position error <=0.25 mm. '
                                   'Resolution 0.01 pH; healthy tau=2..5 s. Product purity >=0.90. '
                                   'Operating pressure 80..250 kPa includes both endpoints. '
                                   'Final actual response must be within 0.5 div of 100*u over u=0..0.8.'})

    def test_preflight_and_freezing_reject_the_ammeter_global_boundary_rule(self):
        import phybench.tasks.ammeter_calibration_fault.robot_free as native
        from tools.repository.check_capabilities import check
        from tools.evaluation.freeze_result_only_contracts import build_contract
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(native, 'SUBMIT_CONTRACT', native.SUBMIT_CONTRACT +
                              ' All inequalities include their boundaries.'):
                with self.assertRaisesRegex(ValueError, 'Private evaluation precision'):
                    check('ammeter_calibration_fault', Path(directory))
                with self.assertRaisesRegex(ValueError, 'Private evaluation precision'):
                    build_contract('ammeter_calibration_fault')

    def test_preflight_and_freezing_reject_a_new_runtime_precision_disclosure(self):
        import phybench.tasks.calorimeter_fault_diagnosis.robot_free as native
        from tools.repository.check_capabilities import check
        from tools.evaluation.freeze_result_only_contracts import build_contract
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(native, 'SUBMIT_CONTRACT', native.SUBMIT_CONTRACT +
                              ' Numerical boundary allowance 1e-12.'):
                with self.assertRaisesRegex(ValueError, 'Private evaluation precision'):
                    check('calorimeter_fault_diagnosis', Path(directory))
                with self.assertRaisesRegex(ValueError, 'Private evaluation precision'):
                    build_contract('calorimeter_fault_diagnosis')


class SharedGpuAdmissionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if sys.platform == 'win32':
            wsl = shutil.which('wsl')
            if not wsl:
                raise unittest.SkipTest('WSL is needed for POSIX deployment helper tests on Windows')
            try:
                probe = subprocess.run(
                    [wsl, '--exec', 'bash', '-lc', 'true'],
                    capture_output=True, timeout=10,
                )
            except (OSError, subprocess.TimeoutExpired) as exc:
                raise unittest.SkipTest(f'WSL bash is unavailable: {exc}') from exc
            output = (probe.stdout + probe.stderr).decode('utf-8', errors='replace')
            if probe.returncode:
                raise unittest.SkipTest(f'WSL bash is unavailable: {output.strip()}')
            cls.command = [wsl, '--exec', 'bash', '-s']
        else:
            cls.bash = shutil.which('bash')
            if not cls.bash:
                raise unittest.SkipTest('Bash is needed for deployment helper behavior tests')
            cls.command = [cls.bash, '-s']
        cls.helper = (ROOT / 'deploy/lib/select-gpu.sh').read_text(encoding='utf8')

    def select(self, requested='', minimum=8192, rows=None, query_failure=False, processes='', pmon_failure=False):
        if rows is None:
            rows = '0, GPU-reserved, 24000, 0\n4, GPU-worker-one, 10000, 35\n5, GPU-worker-two, 2000, 90\n6, GPU-available, 16000, 50\n7, GPU-small, 6000, 0'
        query = 'return 1' if query_failure else "printf '%s\\n' " + shlex.quote(rows)
        pmon = 'return 1' if pmon_failure else "printf '%s\\n' " + shlex.quote('# gpu pid type sm mem command\n' + processes)
        fake = ('nvidia-smi() { if [[ "${1:-}" == --query-gpu=* ]]; then ' + query +
                '; elif [[ "${1:-}" == pmon ]]; then ' + pmon +
                "; else printf '%s\\n' 'mock compute/graphics process list'; fi; }\n")
        code = fake + self.helper + '\nPHYBENCH_GPU_MIN_FREE_MB=' + str(minimum) + '\nphybench_select_gpu ' + shlex.quote(requested)
        # Feed stdin to avoid Windows' legacy bash.exe command-line re-quoting.
        result = subprocess.run(self.command, input=code.encode('utf8'), capture_output=True, timeout=30)
        return subprocess.CompletedProcess(result.args, result.returncode,
                                           result.stdout.decode('utf-8', errors='replace'), result.stderr.decode('utf-8', errors='replace'))

    def test_default_selects_only_allowed_headroom_even_with_existing_service(self):
        result = self.select()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), 'GPU-available')

    def test_pinned_worker_uuid_is_preserved_and_capacity_sharing_is_allowed(self):
        result = self.select('GPU-worker-one')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), 'GPU-worker-one')

    def test_idle_card_wins_over_a_busier_card_with_more_free_memory(self):
        rows = '4, GPU-idle, 12000, 0\n6, GPU-busy, 20000, 85'
        self.assertEqual(self.select(rows=rows, processes='6 501 C 85 10 worker').stdout.strip(), 'GPU-idle')
        self.assertEqual(self.select('GPU-busy', rows=rows).stdout.strip(), 'GPU-busy')

    def test_zero_utilization_with_a_graphics_or_compute_pid_is_shared_capacity(self):
        rows = '4, GPU-used, 20000, 0\n6, GPU-idle, 12000, 0'
        for kind in ('G', 'C'):
            with self.subTest(kind=kind):
                reply = self.select(rows=rows, processes=f'4 501 {kind} 0 10 service')
                self.assertEqual(reply.stdout.strip(), 'GPU-idle', reply.stderr)

    def test_unknown_process_state_uses_shared_capacity_and_idle_ties_use_memory(self):
        rows = '4, GPU-smaller, 12000, 0\n6, GPU-larger, 20000, 0'
        self.assertEqual(self.select(rows=rows).stdout.strip(), 'GPU-larger')
        self.assertEqual(self.select(rows=rows, pmon_failure=True).stdout.strip(), 'GPU-larger')

    def test_reserved_index_all_and_insufficient_capacity_are_rejected(self):
        for requested in ('GPU-reserved', 'all', '4', 'GPU-worker-two'):
            with self.subTest(requested=requested):
                self.assertNotEqual(self.select(requested).returncode, 0)
        self.assertNotEqual(self.select(minimum=30000).returncode, 0)
        self.assertNotEqual(self.select(query_failure=True).returncode, 0)


if __name__ == '__main__':
    unittest.main()
