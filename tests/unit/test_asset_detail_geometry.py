"""Geometry regressions for physical mounting bores and the consumable tray."""
import tempfile
import unittest
from pathlib import Path
import numpy as np
from pxr import Usd, UsdGeom
from phybench.labkit.geometry import optical_breadboard

class DetailGeometryTests(unittest.TestCase):
    def test_mounting_bore_is_recessed_not_a_painted_or_capped_dot(self):
        mesh=optical_breadboard()
        self.assertTrue(np.isfinite(mesh.points).all())
        self.assertTrue(np.isfinite(mesh.normals).all())
        offset=0
        hits=[]
        for count in mesh.counts:
            face=mesh.points[mesh.indices[offset:offset+count]]
            offset+=count
            if np.ptp(face[:,2])>1e-9:
                continue
            # Convex polygons: a vertical ray at the central bore's axis.
            following=np.roll(face[:,:2],-1,axis=0)
            cross=face[:,0]*following[:,1]-face[:,1]*following[:,0]
            if np.all(cross>=-1e-12) or np.all(cross<=1e-12):
                hits.append(face[0,2])
        self.assertTrue(hits)
        self.assertAlmostEqual(max(hits),.0066/2-.004,places=7)
        top=mesh.points[np.isclose(mesh.points[:,2],.0066/2)]
        self.assertGreaterEqual(np.linalg.norm(top[:,:2],axis=1).min(),.003-1e-9)

    def test_tip_rack_is_supported_and_tips_are_separate_hollow_meshes(self):
        from phybench.tasks.protein_working_solution_prep.assets import ProteinWorkingSolutionPrepBench
        with tempfile.TemporaryDirectory() as folder:
            stage=Usd.Stage.CreateInMemory()
            bench=ProteinWorkingSolutionPrepBench(stage,'/World/Experiment',texture_dir=Path(folder)).build()
            root=bench.bench_path+'/Tips'
            tips=[p for p in stage.Traverse() if str(p.GetPath()).startswith(root+'/Tip')]
            self.assertEqual(len(tips),96)
            cache=UsdGeom.BBoxCache(Usd.TimeCode.Default(),['default'])
            base=cache.ComputeWorldBound(stage.GetPrimAtPath(root+'/Box')).ComputeAlignedRange()
            self.assertAlmostEqual(base.GetMin()[2],.47+.024,places=6)
            for prim in tips:
                points=np.array(UsdGeom.Mesh(prim).GetPointsAttr().Get())
                rim=points[np.isclose(points[:,2],.083,atol=1e-7)]
                self.assertEqual(len(rim),32)  # inner and outer rim rings
                self.assertTrue(stage.GetPrimAtPath(root+'/Rail0_0'))

if __name__=='__main__': unittest.main()
