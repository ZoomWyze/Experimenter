"""CPU-only OpenUSD/image audit; does not initialize Isaac or a GPU renderer."""
import json
from pathlib import Path
import unittest
from pxr import Usd, UsdGeom
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
NAMES = ('buffer_prep', 'spectral_mixture_prep', 'refraction', 'ph_meter_fault', 'rc_circuit_fault')


def main():
    rows, failures = [], []
    for task in NAMES:
        stages = images = 0
        for path in (ROOT/'assets'/task).rglob('*'):
            try:
                if path.suffix in ('.usd', '.usda', '.usdc'):
                    stage = Usd.Stage.Open(str(path))
                    if not stage or not stage.GetDefaultPrim():
                        raise ValueError('stage has no default prim')
                    if UsdGeom.GetStageMetersPerUnit(stage) != 1:
                        raise ValueError('stage is not in meters')
                    stages += 1
                elif path.suffix.lower() in ('.png', '.jpg', '.jpeg'):
                    with Image.open(path) as img: img.verify()
                    images += 1
            except Exception as exc:
                failures.append(dict(file=str(path.relative_to(ROOT)), error=str(exc)))
        rows.append(dict(task=task, stages=stages, images=images))
    suite = unittest.TestSuite()
    for test in (
        'tests.unit.test_spectral_mixture_prep.SpectralMixtureTests.test_display_formatter_retains_precision_and_sample_identity',
        'tests.unit.test_rc_circuit_fault.RCCircuitTests.test_display_map_has_voltage_time_and_reference_resistance'):
        suite.addTests(unittest.defaultTestLoader.loadTestsFromName(test))
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    report = dict(kind='CPU OpenUSD and image decode only; not RTX', rows=rows, failures=failures,
                  display_tests_passed=result.wasSuccessful(), display_tests_run=result.testsRun)
    (ROOT/'usd-audit.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps(report))
    if failures or not result.wasSuccessful(): raise SystemExit(1)


if __name__ == '__main__': main()
