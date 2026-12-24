"""Cable envelopes must clear casework, including the moving knife blade."""
import unittest
from itertools import combinations
import numpy as np
from phybench.tasks.ammeter_calibration_fault.wiring import NODES, ROUTES, WIRE_RADIUS, TABLE_Z, wire_paths


class WiringTests(unittest.TestCase):
    def test_slack_rests_on_table_and_crossings_are_separated(self):
        paths=wire_paths()
        endpoints={name:{start,end} for name,start,end,_,_ in ROUTES}
        for name,(_,path) in paths.items():
            lengths=np.linalg.norm(np.diff(path,axis=0),axis=1)
            resting=(path[:-1,2]<TABLE_Z+.0005)&(path[1:,2]<TABLE_Z+.0005)
            self.assertGreater(lengths[resting].sum(),.06,name)
            self.assertLess(path[:,2].max(),max(NODES[n][2] for n in endpoints[name])+.03,name)
            arc=np.r_[0,np.cumsum(lengths)]
            distances=np.linalg.norm(path[:,None,:]-path[None,:,:],axis=2)
            distances[abs(arc[:,None]-arc[None,:])<.015]=np.inf
            self.assertGreater(distances.min(),2*WIRE_RADIUS+.0001,f'{name} self intersection')
        for a,b in combinations(paths,2):
            if {a,b}=={'ShuntSelect_low','ShuntSelect_high'}:
                continue
            p,q=paths[a][1],paths[b][1]
            # Multiple leads intentionally join at the same binding post.
            for n in endpoints[a]&endpoints[b]:
                p=p[np.linalg.norm(p-NODES[n],axis=1)>.015]
                q=q[np.linalg.norm(q-NODES[n],axis=1)>.015]
            minimum=np.linalg.norm(p[:,None,:]-q[None,:,:],axis=2).min()
            # Sub-mm sampling plus a margin detects insulation overlap between
            # samples as well as at sampled centers.
            self.assertGreater(minimum,2*WIRE_RADIUS+.0001,f'{a} / {b}: {minimum}')

    def test_built_mesh_and_range_visibility(self):
        try:
            from pxr import Usd, UsdGeom
        except ImportError:
            self.skipTest('USD runtime required')
        from phybench.tasks.ammeter_calibration_fault.assets import AmmeterBench
        stage=Usd.Stage.CreateInMemory()
        bench=AmmeterBench(stage,'/World').build()
        cache=UsdGeom.BBoxCache(0,['default'])
        cases=['Meters/Ammeter/Case','ReferenceMeter/Case','Source/Case',
               'ReferenceResistor/Body','Shunts/Base','Shunts/low','Shunts/high','Switch/Base']
        bounds=[]
        for case in cases:
            box=cache.ComputeLocalBound(stage.GetPrimAtPath('/World/Bench/'+case)).GetRange()
            bounds.append((np.array(box.GetMin()),np.array(box.GetMax())))
        for name in wire_paths():
            mesh=UsdGeom.Mesh(stage.GetPrimAtPath('/World/Bench/Wires/'+name))
            vertices=np.asarray(mesh.GetPointsAttr().Get())
            self.assertTrue(np.isfinite(vertices).all())
            for low,high in bounds:
                self.assertFalse(((vertices>low)&(vertices<high)).all(axis=1).any(),name)
        for selected in ('low','high'):
            bench.set_state({'range_name':selected})
            for name in ('low','high'):
                prim=stage.GetPrimAtPath('/World/Bench/Wires/ShuntSelect_'+name)
                self.assertEqual(UsdGeom.Imageable(prim).ComputeVisibility(),
                                 'inherited' if name==selected else 'invisible')

    def test_case_clearance(self):
        # Actual builder case dimensions, expanded by the insulation radius.
        boxes = [((.17,.12,.11),(.17,.07,.14)),
                 ((-.17,.12,.11),(.19,.075,.14)),
                 ((-.20,-.17,.095),(.20,.12,.11)),
                 ((-.04,-.05,.055),(.105,.05,.03)),
                 ((.45,.12,.065),(.20,.07,.05)),
                 ((.40,.12,.098),(.06,.04,.016)),
                 ((.50,.12,.098),(.06,.04,.016)),
                 ((.24,-.12,.046),(.11,.05,.012))]
        for name,(_,path) in wire_paths().items():
            self.assertTrue(np.isfinite(path).all(),name)
            self.assertGreaterEqual(path[:,2].min()-WIRE_RADIUS,.04,name)
            for center,size in boxes:
                inside=(np.abs(path-np.asarray(center)) < np.asarray(size)/2+WIRE_RADIUS).all(axis=1)
                self.assertFalse(inside.any(),f'{name} intersects case {center}')

    def test_connections_and_switch_sweep(self):
        paths=wire_paths()
        for name,start,end,_,_ in ROUTES:
            path=paths[name][1]
            np.testing.assert_allclose(path[0],NODES[start])
            np.testing.assert_allclose(path[-1],NODES[end])
            # Transform cable points to blade-local coordinates across its travel.
            for angle in np.linspace(-62,0,63):
                a=np.deg2rad(angle)
                rotation=np.array([[np.cos(a),0,np.sin(a)],[0,1,0],[-np.sin(a),0,np.cos(a)]])
                local=(path-np.array([.20,-.12,.070])) @ rotation
                for center,size in [((.042,0,0),(.084,.010,.003)),((.088,0,.015),(.012,.012,.030))]:
                    hit=(np.abs(local-center)<np.asarray(size)/2+WIRE_RADIUS).all(axis=1)
                    self.assertFalse(hit.any(),f'{name} hits switch at {angle}')


if __name__=='__main__':
    unittest.main()
