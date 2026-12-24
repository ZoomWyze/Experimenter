"""Independent clearance, gravity support and operation/geometry regressions."""
import unittest
from itertools import combinations
import numpy as np
from pxr import Usd, UsdGeom
from phybench.tasks.battery_polarization_diagnosis.wiring import (
    TABLE_Z, WIRE_RADIUS, REST_Z, ROUTES, TERMINALS, wire_paths,
    CELL_CENTER, SPARE_CELL_CENTER,
)


class BatteryCableTests(unittest.TestCase):
    def test_slack_lies_on_table_and_casework_is_clear(self):
        for name, path in wire_paths().items():
            lengths = np.linalg.norm(np.diff(path, axis=0), axis=1)
            rest = (abs(path[:-1, 2]-REST_Z)<1e-7) & (abs(path[1:, 2]-REST_Z)<1e-7)
            self.assertGreater(lengths[rest].sum(), .20, name)
            self.assertGreaterEqual(path[:, 2].min()-WIRE_RADIUS, TABLE_Z-1e-8)
            # Actual fixture and load boxes; terminal/clip components are
            # intentionally contacted and are not classified as case intrusions.
            for center,size in (((-.24,-.25,.065),(.30,.20,.05)),
                                ((.13,-.16,.12),(.24,.23,.16))):
                inside=(np.abs(path-np.array(center)) < np.array(size)/2+WIRE_RADIUS-1e-7).all(axis=1)
                self.assertFalse(inside.any(), (name,center,path[inside][:3]))
            arc=np.r_[0.,np.cumsum(lengths)]
            distance=np.linalg.norm(path[:,None,:]-path[None,:,:],axis=2)
            distance[abs(arc[:,None]-arc[None,:]) < .015]=np.inf
            self.assertGreater(distance.min(),2*WIRE_RADIUS+.0001,name)
        for one,two in combinations(wire_paths().values(),2):
            minimum=np.linalg.norm(one[:,None,:]-two[None,:,:],axis=2).min()
            self.assertGreater(minimum,2*WIRE_RADIUS+.0001)

    def test_all_leads_terminate_at_real_supported_sockets(self):
        from phybench.tasks.battery_polarization_diagnosis.assets import BatteryPolarizationDiagnosisBench
        stage=Usd.Stage.CreateInMemory();bench=BatteryPolarizationDiagnosisBench(stage,'/World').build()
        for i,name in enumerate(('Positive','Negative')):
            path=wire_paths()[name]
            for endpoint,location in ((path[0],'Fixture'),(path[-1],'Load')):
                prim=stage.GetPrimAtPath(f'/World/Bench/{location}/Terminal{i}')
                np.testing.assert_allclose(endpoint,prim.GetAttribute('electrical:terminal').Get(),atol=1e-8)
                self.assertTrue(prim.HasAttribute('electrical:supportZ'))
            mesh=UsdGeom.Mesh(stage.GetPrimAtPath('/World/Bench/Leads/'+name))
            points=np.asarray(mesh.GetPointsAttr().Get())
            self.assertGreaterEqual(points[:,2].min(),TABLE_Z-1e-7)
        # A spare and an installed cell rest at their actual bearing surfaces.
        self.assertAlmostEqual(CELL_CENTER[2]-.028,.09)
        self.assertAlmostEqual(SPARE_CELL_CENTER[2]-.028,.07)
        for replaced in ('cell','connector',None):
            bench.set_state({'replacement':replaced})
            for name in ('Cell','SpareCell','Connector','SpareConnector'):
                original=(bench.cell_positions if 'Cell' in name else bench.connector_positions)
                swap=(replaced=='cell' and 'Cell' in name) or (replaced=='connector' and 'Connector' in name)
                other=('Spare'+name) if not name.startswith('Spare') else name[5:]
                np.testing.assert_allclose(bench.moves[name].Get(), original[other] if swap else original[name])


class ResearchApparatusContactTests(unittest.TestCase):
    def build(self, task, name):
        import importlib
        stage=Usd.Stage.CreateInMemory()
        bench=getattr(importlib.import_module('phybench.tasks.'+task+'.assets'),name)(stage,'/World').build()
        return stage,bench

    def bounds(self,stage,path):
        prim=stage.GetPrimAtPath('/World/Bench/'+path)
        points=np.asarray(UsdGeom.Mesh(prim).GetPointsAttr().Get(),dtype=float)
        return points.min(axis=0),points.max(axis=0)

    def test_optical_components_have_contact_and_common_axis(self):
        stage,bench=self.build('bell_correlation_identification','BellCorrelationIdentificationBench')
        board=self.bounds(stage,'OpticalBreadboard')[1][2]
        for arm in ('Alice','Bob'):
            foot=self.bounds(stage,arm+'/DetectorFoot')
            detector=self.bounds(stage,arm+'/Detector')
            self.assertAlmostEqual(foot[0][2],board,places=6)
            self.assertAlmostEqual(foot[1][2],detector[0][2],places=6)
            ring=self.bounds(stage,arm+'/AnalyzerRing')
            aperture=self.bounds(stage,arm+'/DetectorAperture')
            self.assertAlmostEqual(self.bounds(stage,arm+'/Post')[1][2],ring[0][2],places=6)
            self.assertAlmostEqual((ring[0][2]+ring[1][2])/2,.22,places=6)
            self.assertAlmostEqual((aperture[0][2]+aperture[1][2])/2,.22,places=6)
            marker=np.asarray(UsdGeom.Mesh(stage.GetPrimAtPath('/World/Bench/'+arm+'/Polarizer/Axis')).GetPointsAttr().Get())
            self.assertGreater(np.linalg.norm(marker[:,[0,2]],axis=1).min(),.036)
            self.assertLess(self.bounds(stage,arm+'/SourceRail')[1][2],.10)
        housing=self.bounds(stage,'Source/Housing')
        crystal=self.bounds(stage,'Source/Crystal')
        self.assertAlmostEqual(housing[1][2],crystal[0][2],places=6)

    def test_mortar_is_open_and_powder_holder_touches_drawer(self):
        stage,bench=self.build('solid_state_spinel_preparation','SolidStateSpinelPreparationBench')
        drawer=self.bounds(stage,'XRD/Drawer');holder=self.bounds(stage,'XRD/PowderHolder')
        self.assertAlmostEqual(drawer[1][2],holder[0][2],places=6)
        points=np.asarray(UsdGeom.Mesh(stage.GetPrimAtPath('/World/Bench/Mortar/Bowl')).GetPointsAttr().Get())
        radius=np.linalg.norm(points[:,:2]-np.array([0.,-.32]),axis=1)
        self.assertTrue((radius[points[:,2]>.099]>.06).all())
        self.assertAlmostEqual(self.bounds(stage,'Mortar/Pestle')[0][2],.048,places=6)

    def test_monitor_stands_connect_foot_to_housing_without_floor_intrusion(self):
        for task,name in [('bell_correlation_identification','BellCorrelationIdentificationBench'),
                          ('solid_state_spinel_preparation','SolidStateSpinelPreparationBench'),
                          ('battery_polarization_diagnosis','BatteryPolarizationDiagnosisBench')]:
            stage,bench=self.build(task,name)
            for view in ('meter','plot'):
                foot=self.bounds(stage,view+'/Foot');stand=self.bounds(stage,view+'/Stand');case=self.bounds(stage,view+'/Case')
                self.assertAlmostEqual(foot[0][2],.04,places=6)
                self.assertAlmostEqual(foot[1][2],stand[0][2],places=6)
                self.assertAlmostEqual(stand[1][2],case[0][2],places=6)
