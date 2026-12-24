"""Scientific display events bind to exact instrument face text and plot coordinates."""
import importlib
import unittest


class Face:
    def __init__(self): self.calls=[]
    def set(self,*args,**kwargs): self.calls.append(('text',args,kwargs))
    def set_table(self,*args,**kwargs): self.calls.append(('table',args,kwargs))
    def set_plot(self,*args,**kwargs): self.calls.append(('plot',args,kwargs))
    def set_image(self,*args,**kwargs): self.calls.append(('image',args,kwargs))


class IdentificationSceneTests(unittest.TestCase):
    def test_public_views_resolve_to_scene_cameras(self):
        tasks = (
            'coupled_mode_identification', 'viscoelastic_recovery_identification',
            'hall_transport_identification', 'resistivity_interface_identification',
            'electrochemical_impedance_identification', 'enzyme_inhibition_identification',
            'photoelectric_effect_identification', 'double_slit_geometry_identification',
            'thermal_conductivity_identification', 'hysteresis_memory_identification',
            'isotope_flux_identification', 'nmr_mixture_identification',
            'restriction_map_identification', 'damped_oscillator_identification',
        )
        for task in dict.fromkeys(tasks):
            module = importlib.import_module(f'phybench.tasks.{task}.robot_free')
            scene = importlib.import_module(f'phybench.tasks.{task}.assets')
            bench_class = getattr(scene, ''.join(w.title() for w in task.split('_')) + 'Bench')
            bench = object.__new__(bench_class)
            class CameraFace:
                def camera(self, **kwargs):
                    return ([0., -1., 1.], [0., 0., 1.])
                def set(self, *args, **kwargs):
                    return None
                def set_table(self, *args, **kwargs):
                    return None
                def set_image(self, *args, **kwargs):
                    return None
            bench.faces = {view: CameraFace() for view, _, _ in getattr(bench_class, 'face_specs', ())}
            if task == 'hall_transport_identification':
                bench.faces = {'instruments': CameraFace(), 'transport_plot': CameraFace()}
            if task == 'resistivity_interface_identification':
                bench.faces = {'instruments': CameraFace(), 'sounding_plot': CameraFace()}
                bench.layout_face = CameraFace()
            if task == 'double_slit_geometry_identification':
                bench._display_state = {}
                bench.faces = {name: CameraFace() for name in ('laser', 'screen_scale', 'pattern')}
                bench.set_state = lambda state: None
            if task == 'thermal_conductivity_identification':
                bench.faces = {name: CameraFace() for name in ('heater', 'power_meter', 'temperature_values', 'temperature_values_2', 'thermocouple_array')}
            if task in ('enzyme_inhibition_identification', 'electrochemical_impedance_identification', 'photoelectric_effect_identification', 'hysteresis_memory_identification', 'isotope_flux_identification', 'nmr_mixture_identification', 'restriction_map_identification', 'damped_oscillator_identification'):
                bench.faces = {view: CameraFace() for view in module.VISUAL_VIEWS if view not in ('overview', 'instruments')}
            if task == 'damped_oscillator_identification':
                bench._display_state = {}
                bench._decay_records = []
                bench.mass_body_op = type('TranslateOp', (), {'Set': lambda *args: None})()
                bench.spring = object()
                bench.set_state = lambda state: None
            if task == 'double_slit_geometry_identification':
                original_camera_view = bench_class.camera_view
                bench.camera_view = lambda view: (
                    ([0., -1., 1.], [0., 0., 1.]) if view.startswith('pattern_values_')
                    else original_camera_view(bench, view)
                )
            if task == 'thermal_conductivity_identification':
                bench.faces['temperature_values_2'] = CameraFace()
            for view in module.VISUAL_VIEWS:
                with self.subTest(task=task, view=view):
                    result = bench.camera_view(view)
                    self.assertIsNotNone(result)
                    eye, target = result
                    self.assertEqual(len(eye), 3)
                    self.assertEqual(len(target), 3)
                    self.assertNotEqual(eye, target)

    def test_enzyme_display_preserves_time_sign_precision_and_sample_identity(self):
        from phybench.tasks.enzyme_inhibition_identification.assets import EnzymeInhibitionIdentificationBench
        bench=object.__new__(EnzymeInhibitionIdentificationBench)
        bench.faces={name:Face() for name in ('reaction_trace','kinetic_values','spectrophotometer')}
        bench.sample_face=Face()
        rows=[]
        for point,(time,value) in enumerate(((0.,-.0001),(15.,.0182),(30.,.0367))):
            for instrument,v in (('elapsed_s',time),('absorbance',value)):
                rows.append(dict(reading_id=str(len(rows)),instrument=instrument,value=v,event_id='test-e004',point=point))
        event=dict(kind='kinetic',event_id='test-e004',reading_ids=[r['reading_id'] for r in rows],substrate=.5,inhibitor=.5,duration=30.,sample_id='test-c3')
        state=dict(displayed=rows,events=[event],sample=dict(sample_id='test-c3',substrate=50.,inhibitor=100.))
        bench.set_state(state)
        self.assertEqual(bench.faces['reaction_trace'].calls[-1][1],([0.,15.,30.],[-.0001,.0182,.0367]))
        self.assertEqual(bench.faces['kinetic_values'].calls[-1][0],'image')
        self.assertEqual(bench.faces['kinetic_values'].calls[-1][1][0].size,(1024,512))
        from unittest.mock import patch
        from phybench.tasks.enzyme_inhibition_identification.instrument_panel import panel
        with patch('phybench.tasks.enzyme_inhibition_identification.instrument_panel.ImageDraw.Draw') as draw:
            panel(rows,event,kinetic=True)
        texts=[c.args[1] for c in draw.return_value.text.call_args_list]
        for text in ('Event: test-e004',':a0   -0.0001 AU',':t1   15.0 s',':a2   0.0367 AU','Cuvette: test-c3'):
            self.assertIn(text,texts)
        self.assertEqual(bench.sample_face.calls[-1][1][0][0],'test-c3')
        bench.set_state({})
        self.assertEqual(bench.faces['reaction_trace'].calls[-1][1],([],[]))

    def test_impedance_display_preserves_imaginary_sign_and_frequency(self):
        from phybench.tasks.electrochemical_impedance_identification.assets import ElectrochemicalImpedanceIdentificationBench
        bench=object.__new__(ElectrochemicalImpedanceIdentificationBench)
        bench.faces={name:Face() for name in ('nyquist_plot','bode_plot','impedance_meter')}
        bench.cell_face=Face()
        rows=[dict(reading_id=str(n),instrument=key,value=value) for n,(key,value) in enumerate((('frequency_hz',.01),('z_real',541.2),('z_imag',-318.7)))]
        bench.set_state(dict(displayed=rows,events=[dict(kind='cell',event_id='test-e000',amplitude=8.,reading_ids=['0','1','2'])],connection='cell',amplitude=8.,elapsed_s=800.))
        self.assertEqual(bench.faces['nyquist_plot'].calls[-1][1],([541.2],[318.7]))
        self.assertEqual(bench.faces['impedance_meter'].calls[-1][0],'image')
        self.assertEqual(bench.faces['impedance_meter'].calls[-1][1][0].size,(1024,512))
        from unittest.mock import patch
        from phybench.tasks.electrochemical_impedance_identification.instrument_panel import impedance_panel
        with patch('phybench.tasks.electrochemical_impedance_identification.instrument_panel.ImageDraw.Draw') as draw:
            impedance_panel(rows,dict(event_id='test-e000',kind='cell',amplitude=8.))
        texts=[c.args[1] for c in draw.return_value.text.call_args_list]
        for text in ('0.0100 Hz','541.2 ohm','-318.7 ohm','Event: test-e000'):
            self.assertIn(text,texts)
        self.assertEqual(bench.faces['bode_plot'].calls[-1][1][0],[-2.])
        self.assertIn('Current AC = 8.00 mV',bench.cell_face.calls[-1][1][0])
