"""Composition and legibility requirements independent of Isaac's renderer."""
import unittest

import numpy as np
from pxr import Gf, Usd, UsdGeom

from phybench.labkit.instrument_face import display_image
from phybench.labkit.instrument_rack import assemble_station
from phybench.labkit.overview import apparatus_points, fit_overview, FRAME_FILL


class PublicationOverviewTests(unittest.TestCase):
    def test_console_groups_only_adjacent_screens_behind_glass(self):
        stage = Usd.Stage.CreateInMemory()
        root = "/Experiment"
        for i,(x,y) in enumerate(((-.15,.1),(.15,.1),(.85,.1),(.15,.4))):
            panel = UsdGeom.Mesh.Define(stage, root+f"/Bench/M{i}/Display")
            panel.CreatePointsAttr([(x+u,y,.85+v) for u in (-.12,.12) for v in (-.06,.06)])
        slab = UsdGeom.Cube.Define(stage,root+"/Bench/Environment/BenchTop")
        pts = apparatus_points(stage,root)
        for _ in range(2):
            assemble_station(stage,root,pts)
        self.assertEqual(slab.ComputeVisibility(),"invisible")
        cache = UsdGeom.BBoxCache(Usd.TimeCode.Default(),["default","render"])
        def extent(path):
            return cache.ComputeWorldBound(stage.GetPrimAtPath(root+"/Station/"+path)).ComputeAlignedRange()
        frame = extent("Console0/Fascia")
        self.assertGreater(frame.GetMin()[1],.1)
        self.assertLess(frame.GetMax()[0],.4)
        self.assertGreater(frame.GetSize()[0],.54)
        self.assertFalse(stage.GetPrimAtPath(root+"/Station/Console1"))
        self.assertAlmostEqual(extent("Carrier/Surface").GetMax()[2],.51)
        self.assertAlmostEqual(extent("Carrier/Isolator").GetMin()[2],.47)

    def test_perspective_bounds_and_orientation(self):
        rng = np.random.default_rng(57)
        for scale in ((.2,.05,1.2), (1,.8,.45), (35,4,1.8)):
            points = rng.uniform(-1,1,(120,3))*scale
            for aspect,lens in ((1.6,1.47),(16/9,.89),(4/3,1.2)):
                eye,at = fit_overview(points,aspect=aspect,lens=lens)
                d = np.subtract(eye,at)
                self.assertAlmostEqual(np.rad2deg(np.arctan2(d[0],-d[1])),18.)
                self.assertAlmostEqual(np.rad2deg(np.arcsin(d[2]/np.linalg.norm(d))),24.)
                m = Gf.Matrix4d().SetLookAt(Gf.Vec3d(*eye),Gf.Vec3d(*at),Gf.Vec3d(0,0,1))
                local = np.column_stack((points,np.ones(len(points)))) @ np.asarray(m)
                self.assertTrue((local[:,2]<0).all())
                uv = local[:,:2]*[1,aspect]*lens/-local[:,2:3]
                self.assertAlmostEqual(np.max(np.abs(uv)),FRAME_FILL/2)
                self.assertAlmostEqual(np.max(np.ptp(uv,axis=0)),FRAME_FILL)

    def test_excludes_spare_bottles_and_parked_rays(self):
        stage = Usd.Stage.CreateInMemory()
        for key,z in (("Bench/Panel",.87),("Bench/Shelf/Bottle0/Body",2.3),
                      ("Bench/Environment/TileWall",1.8),("Rays/Spare",.12)):
            cube = UsdGeom.Cube.Define(stage,"/Experiment/"+key)
            cube.CreateSizeAttr(.1)
            cube.AddTranslateOp().Set(Gf.Vec3d(0,0,z))
        points = apparatus_points(stage,"/Experiment")
        self.assertAlmostEqual(points[:,2].max(),.92)
        self.assertAlmostEqual(points[:,2].min(),.82)

    def test_readout_has_margin_and_high_contrast(self):
        image = display_image("THERMOCOUPLE ARRAY", ("Temperature = 103.0 degC","Channel 04"))
        rgb = np.array(image) / 255.
        linear = np.where(rgb<=.04045, rgb/12.92, ((rgb+.055)/1.055)**2.4)
        luminance = linear @ [.2126,.7152,.0722]
        for region in (luminance[:135], luminance[150:]):
            self.assertGreater((np.median(region)+.05)/(np.percentile(region,3)+.05),7.)
            self.assertTrue((region[:,:20]>.6).all())
            self.assertTrue((region[:,-20:]>.6).all())
