"""Scientific and evidence regressions for the independent string task."""
import copy
import json
from unittest.mock import patch
import tempfile
import unittest
from pathlib import Path
import numpy as np
from phybench.tasks.string_resonance_identification.model import StringModel, response
from phybench.tasks.string_resonance_identification.robot_free import StringLab, StringVisualLab
from phybench.core.sparse_observation import sparse_fault
from phybench.tasks.string_resonance_identification.robot_free import reference_solve
from phybench.tasks.string_resonance_identification.evaluator import evaluate_episode


class StringTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def lab(self,level='L1',visual=False):
        return (StringVisualLab if visual else StringLab)(seed=3,difficulty=level,output_dir=Path(self.tmp.name))

    def test_modal_scaling_fixed_nodes_and_linear_drive(self):
        m = StringModel(3,'L1')
        f = m.fundamental(.8,4)
        self.assertAlmostEqual(m.fundamental(.4,16),4*f)
        a,b = m.profile(f,.8,4,1)
        self.assertEqual([a[0],a[-1],b[0],b[-1]],[0]*4)
        np.testing.assert_allclose(response(f,f,.04,.5),response(f,f,.04)/2)

    def test_numeric_table_preserves_anomaly_and_visual_boundary(self):
        for level in ('L1','L2','L3','L4'):
            lab = self.lab(level)
            result = lab.wait(2)['observation']
            table = result['acquisition_table']
            rows = result['readings']
            self.assertEqual(table['frequency_hz'], rows[0]['value'])
            np.testing.assert_allclose(table['displacement_0_mm'], [r['value'] for r in rows[3:28]])
            np.testing.assert_allclose(table['displacement_90_mm'], [r['value'] for r in rows[28:53]])
            self.assertEqual(lab.read_instruments()['observation']['acquisition_table'], table)
            self.assertEqual(len(lab.records), 1)
            self.assertNotIn('acquisition_table', self.lab(level,visual=True).wait(2)['observation'])
        for ideal, disturbed in (('L1', 'L2'), ('L3', 'L4')):
            a, b = self.lab(ideal), self.lab(disturbed)
            shifts = [b.wait(2)['observation']['acquisition_table']['frequency_hz'] -
                      a.wait(2)['observation']['acquisition_table']['frequency_hz'] for _ in range(3)]
            self.assertEqual(sorted(shifts), [0., 0., b._config['anomaly']['frequency_offset_hz']])

    def test_local_anomaly_immutable_reopen_and_repeat(self):
        a,b = self.lab(),self.lab('L2')
        while not sparse_fault(b.seed, b.task_id, len(b.records)):
            a.wait(2); b.wait(2)
        sample = len(b.records)
        a.wait(2); b.wait(2)
        np.testing.assert_array_equal(a.records[sample]['y0'], b.records[sample]['y0'])
        np.testing.assert_array_equal(a.records[sample]['y90'], b.records[sample]['y90'])
        first = sample * 53
        self.assertAlmostEqual(b._displayed[first]['value']-a._displayed[first]['value'],
                               b._config['anomaly']['frequency_offset_hz'])
        initial = copy.deepcopy(b._displayed[-53:])
        self.assertEqual(b.read_instruments()['observation']['current'],initial)
        a.wait(2); b.wait(2)
        self.assertEqual([{k:v for k,v in r.items() if k!='reading_id'} for r in a._displayed[-53:]],[{k:v for k,v in r.items() if k!='reading_id'} for r in b._displayed[-53:]])
        self.assertEqual(b._displayed[first:first+53],initial)

    def test_invalid_actions_atomic_and_visual_has_no_values(self):
        lab = self.lab(visual=True)
        for value in (float('nan'),True,0,251):
            self.assertFalse(lab.set_frequency(value)['success'])
            self.assertEqual(lab.frequency,20)
        result = lab.wait(2)
        self.assertTrue(all('value' not in row for row in result['observation']['readings']))
        self.assertFalse(lab.read_instruments()['success'])
        self.assertEqual(lab.capture_request('wait',{},result)['views'],
                         ['generator','string_phase_0_table','string_phase_90_table'])

    def test_notebook_correction_is_atomic_and_never_grades_values(self):
        lab = self.lab('L2',visual=True)
        lab.wait(2)
        rows = lab.privileged_reference_readings()
        lab.record_acquisition(0,rows[0]['value'],rows[1]['value'],rows[2]['value'],
            [r['value'] for r in rows[3:28]],[r['value'] for r in rows[28:53]])
        before = copy.deepcopy(lab._notebook)
        correction = {k:rows[3][k] for k in ('reading_id','instrument','value','unit')}
        correction['value'] += 100
        invalid = dict(correction,reading_id='invented')
        self.assertFalse(lab.correct_readings([correction,invalid])['success'])
        self.assertEqual(lab._notebook,before)
        result = lab.correct_readings([correction])
        self.assertTrue(result['success'])
        self.assertNotIn('value',result['observation'])
        self.assertEqual(lab._notebook[0][3]['value'],correction['value'])
        self.assertEqual(lab._displayed,rows)
        self.assertEqual(len(lab.records),1)
        lab.correct_readings([before[0][3]])
        self.assertEqual(lab._notebook,before)

    def test_reference_passes_current_contract_on_both_tracks(self):
        from phybench.core.execution import request_count

        for level in ('L1', 'L2', 'L3', 'L4'):
            for visual in (False, True):
                with self.subTest(level=level, visual=visual):
                    lab = self.lab(level, visual)
                    reference_solve(lab)
                    result = evaluate_episode(lab, lab.submitted_answer)
                    self.assertTrue(result['passed'], result['reason'])
                    self.assertLessEqual(request_count(lab), 200)

    def test_prediction_parser_rejects_invalid_notebook_entries(self):
        from phybench.tasks.string_resonance_identification.evaluator import parse_prediction

        value = dict(length_m=.8, tension_n=4, mode=1, frequency_hz=30)
        self.assertEqual(parse_prediction(json.dumps(value)), value)
        invalid = (
            ' '.join(map(str, range(5, 251))), json.dumps([value, value]),
            json.dumps({**value, 'mode': True}), json.dumps({**value, 'frequency_hz': float('nan')}),
            json.dumps({**value, 'extra': 1}), json.dumps(value)[:-1] + ',"mode":1}',
        )
        for candidate in invalid:
            self.assertIsNone(parse_prediction(candidate))

    def test_all_phase_values_map_to_plot_and_table_positions(self):
        from PIL import ImageDraw
        from phybench.tasks.string_resonance_identification.textures import phase_image,phase_texture
        values = [round((i-12)*.02,2) for i in range(25)]
        original_text = ImageDraw.ImageDraw.text
        for phase in (0,90):
            text_calls = []
            def capture(draw,xy,text,*args,**kwargs):
                text_calls.append((xy,text))
                return original_text(draw,xy,text,*args,**kwargs)
            with patch.object(ImageDraw.ImageDraw,'text',capture):
                image = phase_image(values,phase,37)
            bound = max(.1,max(abs(v) for v in values)*1.15)
            for i,value in enumerate(values):
                column,row = divmod(i,13)
                self.assertIn(((70+column*780,572+row*90),f'{i:02d}'),text_calls)
                self.assertIn(((220+column*780,560+row*90),f'{value:+.2f}'),text_calls)
                x,y = round(100+i*1400/24),round(355-value*125/bound)
                self.assertEqual(image.getpixel((x,y)),(15,65,145))
            self.assertTrue(any(f'{phase} deg' in text and '37' in text for _,text in text_calls))
            from PIL import Image
            with Image.open(phase_texture(values,phase,37)) as saved:
                self.assertEqual(saved.tobytes(),image.tobytes())


if __name__=='__main__': unittest.main()
