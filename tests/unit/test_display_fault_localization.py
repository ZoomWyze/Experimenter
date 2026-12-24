"""Final reliability targets follow changed values, not adjacent coordinates."""
import copy
import tempfile
import unittest

from phybench.core.measurement_diagnosis import correct, targets
from phybench.robot_free.plugins import get_robot_free_plugin


TASKS = ('nmr_mixture_identification', 'enzyme_inhibition_identification',
         'competitive_adsorption_identification', 'hysteresis_memory_identification',
         'thermal_conductivity_identification', 'double_slit_geometry_identification')


def acquire(lab, task):
    if task == 'nmr_mixture_identification':
        lab.acquire()
    elif task == 'enzyme_inhibition_identification':
        lab.load_cuvette(); lab.dispense('substrate', 100); lab.dispense('inhibitor', 0)
        lab.fill_buffer(); lab.add_enzyme(); lab.acquire(60)
    elif task == 'competitive_adsorption_identification':
        lab.replace_cartridge(); lab.acquire(10)
    elif task == 'hysteresis_memory_identification':
        lab.ramp_field(1800 if len(lab.events) % 2 == 0 else -1800, 10)
    elif task == 'thermal_conductivity_identification':
        lab.set_power(10); lab.wait_steady(600)
    else:
        lab.capture_pattern()


class DisplayFaultLocalizationTests(unittest.TestCase):
    def test_targets_equal_changed_quantized_values_across_pairs_and_tracks(self):
        """Independent paired displays detect wrong neighbours and clipping edges."""
        with tempfile.TemporaryDirectory() as folder:
            for task in TASKS:
                plugin = get_robot_free_plugin(task)
                for seed in (0, 7, 19):
                    for visual in (False, True):
                        factory = plugin.create_visual_lab if visual else plugin.create_lab
                        for low, high in (('L1', 'L2'), ('L3', 'L4')):
                            with self.subTest(task=task, seed=seed, visual=visual, pair=(low, high)):
                                labs = [factory(seed=seed, difficulty=l, output_dir=folder) for l in (low, high)]
                                for _ in range(3):
                                    for lab in labs: acquire(lab, task)
                                clean, noisy = labs
                                changed = [dict(observation={'reading_id': b['reading_id']}, quantity=b['instrument'])
                                           for a, b in zip(clean._displayed, noisy._displayed)
                                           if a['value'] != b['value']]
                                self.assertEqual(len(clean._displayed), len(noisy._displayed))
                                self.assertTrue(changed)
                                self.assertEqual(targets(clean), [])
                                self.assertEqual(targets(noisy), changed)
                                good = dict(measurement_assessment=dict(anomaly_detected=True, affected_readings=changed))
                                self.assertTrue(correct(noisy, good))
                                for mutated in (changed[:-1], changed + [changed[0]],
                                                changed + [dict(observation={'reading_id': next(
                                                    r['reading_id'] for r in noisy._displayed
                                                    if r['reading_id'] not in {x['observation']['reading_id'] for x in changed})},
                                                    quantity=noisy._displayed[0]['instrument'])]):
                                    self.assertFalse(correct(noisy, dict(measurement_assessment=dict(
                                        anomaly_detected=True, affected_readings=mutated))))
                                # Viewing the event again must not change values or target membership.
                                before = copy.deepcopy(noisy._displayed)
                                before_targets = targets(noisy)
                                read=(getattr(noisy, 'privileged_reference_readings', noisy.reference_readings)
                                      if visual else noisy.read_instruments)
                                read(); read()
                                self.assertEqual(noisy._displayed, before)
                                self.assertEqual(targets(noisy), before_targets)
                                # The next eligible acquisition is clean; existing bad IDs persist.
                                n = len(noisy._displayed)
                                acquire(clean, task); acquire(noisy, task)
                                self.assertEqual([r['value'] for r in clean._displayed[n:]],
                                                 [r['value'] for r in noisy._displayed[n:]])
                                self.assertEqual(targets(noisy), before_targets)

    def test_reference_uses_discrepant_values_without_private_selector(self):
        """The reference must not promote clean neighbours to satisfy the grader."""
        from phybench.robot_free.reference_review import observation_review
        from types import SimpleNamespace
        for task, key, coordinate in (('nmr_mixture_identification', 'window', 2),
                                       ('enzyme_inhibition_identification', 'point', 1)):
            rows=[]; events=[]
            for event, value in enumerate((1., 1.2, 1.)):
                ids=[]
                for c, v in ((coordinate, value), (coordinate+1, 1.)):
                    rid=f'{event}-{c}';ids.append(rid)
                    rows.append(dict(reading_id=rid, instrument='signal' if key=='window' else 'absorbance',
                                     value=v if key=='point' else v*100, event_id=str(event), **{key:c}))
                events.append(dict(reading_ids=ids))
            lab=SimpleNamespace(task_id=task, _displayed=rows, events=events)
            review=observation_review(lab,{})
            self.assertEqual([x['observation']['reading_id'] for x in review['readings']], [f'1-{coordinate}'])


if __name__ == '__main__': unittest.main()
