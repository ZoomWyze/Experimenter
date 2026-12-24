"""Cable routing, endpoint and state-interface regressions."""
import unittest
from pathlib import Path
import numpy as np
from pxr import Usd, UsdGeom
from phybench.labkit.electrical import rounded_route
ROOT=Path(__file__).resolve().parents[2]
TASKS=('opamp_distortion_diagnosis','rc_circuit_fault',
       'hall_transport_identification','electrochemical_impedance_identification',
       'photoelectric_effect_identification','hysteresis_memory_identification')
class ElectricalAssetRoutes(unittest.TestCase):
    def test_rounding_retains_endpoints_and_stays_within_waypoint_bounds(self):
        points=np.array([(0,0,0),(1,0,0),(1,1,0),(2,1,0)],float)
        route=rounded_route(points)
        np.testing.assert_array_equal(route[0],points[0])
        np.testing.assert_array_equal(route[-1],points[-1])
        self.assertTrue((route>=points.min(0)).all() and (route<=points.max(0)).all())
        self.assertTrue((np.linalg.norm(np.diff(route,axis=0),axis=1)>0).all())
    def test_exported_cables_have_finite_routes_and_no_table_penetration(self):
        for task in TASKS:
            with self.subTest(task=task):
                stage=Usd.Stage.Open(str(ROOT/'assets'/task/'layouts'/f'{task}_scene_layout.usda'))
                self.assertFalse(stage.GetCompositionErrors())
                cables=[p for p in stage.Traverse() if p.GetAttribute('electrical:route')]
                self.assertGreaterEqual(len(cables),3)
                for prim in cables:
                    route=np.asarray(prim.GetAttribute('electrical:route').Get())
                    radius=prim.GetAttribute('electrical:radius').Get()
                    self.assertTrue(np.isfinite(route).all())
                    self.assertGreaterEqual(route[:,2].min()-radius,.04-1e-6)
                    mesh=UsdGeom.Mesh(prim)
                    points=np.asarray(mesh.GetPointsAttr().Get())
                    self.assertTrue(np.isfinite(points).all())
                    self.assertGreaterEqual(points[:,2].min(),.04-1e-6)
    def test_leads_clear_main_instrument_cases(self):
        cases = {
            'opamp_distortion_diagnosis': ('scope/Case','generator/Case','power_meter/Case','circuit_board/Case'),
            'photoelectric_effect_identification': ('VoltageSupply/Body','Voltmeter/Housing','Ammeter/Housing'),
            'rc_circuit_fault': ('VoltageMeter/Case','Ohmmeter/Case','Source/Case','Controls/Case'),
            'hall_transport_identification': ('instruments/Case','transport_plot/Case','Breakout/Body'),
            'hysteresis_memory_identification': ('Supply/Body','Fluxmeter/Body'),
        }
        for task,names in cases.items():
            stage=Usd.Stage.Open(str(ROOT/'assets'/task/'layouts'/f'{task}_scene_layout.usda'))
            bench=next(p for p in stage.Traverse() if p.GetName()=='Bench' and p.IsA(UsdGeom.Xform))
            for name in names:
                body=stage.GetPrimAtPath(str(bench.GetPath())+'/'+name)
                points=np.asarray(UsdGeom.Mesh(body).GetPointsAttr().Get())
                # Interior-only check excludes intended socket/surface contact.
                lower,upper=points.min(0)+.003,points.max(0)-.003
                for prim in stage.Traverse():
                    attr=prim.GetAttribute('electrical:route')
                    if not attr: continue
                    if prim.GetAttribute('electrical:internal').Get(): continue
                    line=prim.GetAttribute('electrical:centerline').Get()
                    route=np.asarray(line) if line is not None else rounded_route(attr.Get())
                    samples=np.concatenate([np.linspace(a,b,max(2,int(np.linalg.norm(b-a)/.001)))
                                            for a,b in zip(route,route[1:])])
                    inside=((samples>lower)&(samples<upper)).all(axis=1)
                    self.assertFalse(inside.any(),f'{task}: {prim.GetPath()} penetrates {name}')

    def test_digital_displays_emit_the_same_public_texture(self):
        from pxr import UsdShade
        for task in ('opamp_distortion_diagnosis',):
            stage=Usd.Stage.Open(str(ROOT/'assets'/task/'layouts'/f'{task}_scene_layout.usda'))
            found=0
            for prim in stage.Traverse():
                if not prim.IsA(UsdShade.Shader): continue
                shader=UsdShade.Shader(prim)
                if shader.GetIdAttr().Get()!='UsdPreviewSurface': continue
                emission=shader.GetInput('emissiveColor')
                if not emission or not emission.HasConnectedSource(): continue
                # Emission has a separate gain sampler but must show exactly
                # the same public image and UVs as diffuse.
                emission_source = emission.GetConnectedSource()[0]
                diffuse_source = shader.GetInput('diffuseColor').GetConnectedSource()[0]
                self.assertEqual(emission_source.GetInput('file').Get(),
                                 diffuse_source.GetInput('file').Get())
                self.assertEqual(emission_source.GetInput('st').GetAttr().GetConnections(),
                                 diffuse_source.GetInput('st').GetAttr().GetConnections())
                self.assertEqual(emission_source.GetInput('sourceColorSpace').Get(), 'sRGB')
                scale = emission_source.GetInput('scale').Get()
                self.assertTrue(all(value > 0 for value in scale[:3]))
                found+=1
            self.assertGreaterEqual(found,2)

    def test_rc_visibility_contract_is_preserved(self):
        from phybench.tasks.rc_circuit_fault.assets import wire_visibility
        for selection in ('device','reference'):
            for mode in ('charge','discharge','isolated'):
                state=dict(selection=selection,mode=mode)
                visibility=wire_visibility(state)
                self.assertEqual(sum(visibility.values()),0 if mode=='isolated' else 2)
                self.assertFalse(visibility['Feed'] and visibility['ReferenceFeed'])
if __name__=='__main__': unittest.main()
