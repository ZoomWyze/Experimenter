"""Keep reported direction cues out of every actual public task entry point."""
import importlib
import json
import tempfile
import unittest

from phybench.core.public_precision import require_private_precision
from phybench.robot_free.isolation import dispatch, public_tools
from phybench.robot_free.plugins import get_robot_free_plugin
from phybench.studio.catalog import get_task_config, system_instructions_for
from phybench.tasks import get_task
from tools.evaluation.run_numerical_model import numeric_task


# These are reported disclosures, rather than a general ban on science words.
FORBIDDEN = {
    'ammeter_calibration_fault': ('all inequalities include their boundaries',),
    'coupled_assay_diagnosis': ('reporter inhibition',),
    'gas_seal_diagnosis': ('pressure-dependent leakage',),
    'enzyme_fractionation_prep': ('assess its applicability across temperature',),
}
PUBLIC_SCIENCE = {
    'ammeter_calibration_fault': (
        'constant shunt and constant zero give an affine deflection-current relation',
        'Reference resolution 0.00001 V',
        'response must be within 0.5 div of 100*u on both ranges over u=0..0.8'),
    'coupled_assay_diagnosis': (
        'v1=a*vmax*target_dose*S/(0.20+S)',
        'v2=capacity*reporter_dose*I/(0.05+I)',
        'Restore an actual healthy reporter with capacity0.04..0.06 mM/s'),
    'gas_seal_diagnosis': (
        'Ideal gas PV=nRT', 'Known baseline dn/dt=-K*(P-Pambient)',
        'final conductance must be <=1e-12 mol/(s Pa)'),
    'enzyme_fractionation_prep': (
        'capacity_i=V*exp(18*(theta_i-s))mg',
        's=1000*salt_mmol/(volume_ml*(3900+8.75*T))',
        'Temperature control is available from 4 to 20 C',
        'native specific activity >=80 U/mg E'),
}


class PublicPromptCueRepairsTests(unittest.TestCase):
    def test_all_levels_and_tracks_remove_cues_and_preserve_public_science(self):
        cells = 0
        with tempfile.TemporaryDirectory() as directory:
            for task_id, phrases in FORBIDDEN.items():
                contract = importlib.import_module(f'phybench.tasks.{task_id}.contract')
                constants = {k: v for k, v in vars(contract).items()
                             if k.isupper() and isinstance(v, (str, dict))}
                native = importlib.import_module(f'phybench.tasks.{task_id}.studio').STUDIO
                plugin = get_robot_free_plugin(task_id)
                for level in get_task(task_id).metadata['difficulties']:
                    for visual in (False, True):
                        with self.subTest(task=task_id, level=level, visual=visual):
                            lab = (plugin.create_visual_lab if visual else plugin.create_lab)(
                                seed=7, difficulty=level, output_dir=directory)
                            cfg = get_task_config(task_id) if visual else numeric_task(task_id, lab)
                            source_help = lab.help()
                            public_help = dispatch(public_tools(lab), dict(name='help', args=[], kwargs={}))
                            public = [cfg.task_prompt, cfg.tools, system_instructions_for(cfg),
                                      source_help, public_help]
                            require_private_precision(public)
                            full = json.dumps([constants, native.task_prompt, native.tools, public]).lower()
                            for phrase in phrases:
                                self.assertNotIn(phrase, full)
                            # Check what actually reaches the model, not just raw constants.
                            help_text = json.dumps(public_help)
                            for phrase in PUBLIC_SCIENCE[task_id]:
                                self.assertIn(phrase, help_text)
                            submit = next(t for t in cfg.tools if t['name'] == 'submit')
                            self.assertIn('observation_review', submit['parameters']['required'])
                            cells += 1
        self.assertEqual(cells, 32)


if __name__ == '__main__':
    unittest.main()
