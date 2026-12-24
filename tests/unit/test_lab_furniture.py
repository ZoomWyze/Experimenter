"""Contacts in the authored meshes, independently of the scientific simulator."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
from pxr import Usd, UsdGeom

from phybench.labkit.laboratory import build_workbench
from tools.assets.export_procedural_scene import build
from tools.assets.export_lab_review import export


class LabFurnitureTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        env = patch.dict(os.environ, PHYBENCH_STUDIO_CAPTURE_ROOT=str(self.root / "capture"))
        env.start()
        self.addCleanup(env.stop)

    def bounds(self, path):
        prim = self.stage.GetPrimAtPath(self.root_path + "/" + path)
        self.assertTrue(prim, path)
        cache = UsdGeom.BBoxCache(Usd.TimeCode.Default(), ["default"])
        box = cache.ComputeWorldBound(prim).ComputeAlignedRange()
        return np.array([box.GetMin(), box.GetMax()])

    def bench(self, task):
        self.stage, _, scene = build(task)
        self.root_path = scene.bench.bench_path
        return scene.bench

    def test_transparent_tubes_clear_absorbance_readout(self):
        bench = self.bench("protein_working_solution_prep")
        eye, target = map(np.asarray, bench.camera_view("spectrophotometer"))
        # Project each tube's full bounding box onto the front-facing display.
        # Transparent meshes can distort digits even when opaque depth tests pass.
        screen = self.bounds("spectrophotometer/Display")
        base = self.bounds("Rack/Base")
        self.assertLess(self.bounds("Balance/Case")[1, 0], base[0, 0])
        for i in range(8):
            tube = self.bounds(f"Rack/Tube{i}")
            self.assertAlmostEqual(tube[0, 2], base[1, 2], places=6)
            self.assertTrue(np.all(tube[0, :2] >= base[0, :2]))
            self.assertTrue(np.all(tube[1, :2] <= base[1, :2]))
            for x in tube[:, 0]:
                for y in tube[:, 1]:
                    self.assertGreater(y, eye[1])
                    projected = eye[0] + (x - eye[0]) * (target[1] - eye[1]) / (y - eye[1])
                    self.assertLess(projected, screen[0, 0])

    def test_fraction_flasks_and_liquids_follow_tier_heights(self):
        bench = self.bench("isopentyl_acetate_prep")
        bench.set_state({"liquid_volumes": {f"fraction{i+1}": 1.0 for i in range(16)}})
        for i in range(16):
            row = i // 4
            support = f"Receivers/Tier{row}" if row else "Receivers/Rack"
            self.contact(support, f"Receivers/Flask{i}")
            flask = self.bounds(f"Receivers/Flask{i}")
            liquid = self.bounds(f"Receivers/Liquid{i}")
            self.assertTrue(np.all(liquid[0] > flask[0]))
            self.assertTrue(np.all(liquid[1] < flask[1]))

    def contact(self, bottom, top):
        a, b = self.bounds(bottom), self.bounds(top)
        self.assertAlmostEqual(a[1, 2], b[0, 2], places=6)
        self.assertTrue(np.all(np.minimum(a[1,:2],b[1,:2]) > np.maximum(a[0,:2],b[0,:2])))

    def test_load_path(self):
        self.stage = Usd.Stage.CreateInMemory()
        self.root_path = "/World/Room"
        build_workbench(self.stage)
        self.assertAlmostEqual(self.bounds("Table")[1,2], .47, places=6)
        self.assertAlmostEqual(self.bounds("Floor")[1,2], -.395, places=6)
        for i in range(2):
            for j in range(4):
                leg = f"Frame/Leg{i}_{j}"
                chain = ["Floor",leg+"Pad",leg+"Adjuster",leg+"Ferrule",leg,
                         f"Frame/Rail{i}","TableEdge","Table"]
                for lower, upper in zip(chain, chain[1:]):
                    self.contact(lower,upper)

    def test_fraction_rack_and_clearance(self):
        self.bench("column_chromatography_prep")
        for i in range(24):
            self.contact("Rack/Base",f"Rack/Vial{i}")
            self.assertAlmostEqual(self.bounds(f"Rack/Fill{i}/Liquid")[0,2] -
                                   self.bounds(f"Rack/Vial{i}")[0,2],.002,places=6)
        self.assertGreater(self.bounds("Column/Tip")[0,2],self.bounds("Column/Receiver")[1,2])
        self.contact("TLC/Seat","TLC/Plate")

    def test_slits_clear_the_carrier(self):
        self.stage, _, scene = build("double_slit_geometry_identification")
        self.root_path = scene.bench.bench_path
        mask = self.bounds("SlitPlate/Cartridge")
        self.assertAlmostEqual(self.bounds("Laser/Beam")[1,0], mask[0,0], places=6)
        for distance in (.9, 1., 1.1, 1.2, 1.3, 1.):
            scene.bench.set_state({"distance_m": distance})
            beam = self.bounds("Laser/Path")
            screen = self.bounds("Screen/Panel")
            self.assertAlmostEqual(beam[0,0], mask[1,0], places=6)
            self.assertAlmostEqual(beam[1,0], screen[0,0], places=6)
            self.assertAlmostEqual(screen[0,0] - mask[:,0].mean(), distance, places=6)
            self.assertLess(self.bounds("Screen/Foot0")[1,0],self.bounds("Table")[1,0])
            for name in ("SlitMount","Carrier/Header","Carrier/Side0","Carrier/Side1"):
                part = self.bounds(name)
                self.assertTrue(np.any(beam[1] < part[0]) or np.any(part[1] < beam[0]), name)
        self.contact("RailShoe0","Rail")
        self.contact("Laser/Pedestal","Laser/Body")

    def test_windings_have_clearance_and_a_central_gap(self):
        self.bench("hall_transport_identification")
        self.assertLess(self.bounds("Magnet/Crossbar0")[1,2], self.bounds("Magnet/Coil0")[0,2])
        self.assertLess(self.bounds("Magnet/Coil1")[1,2], self.bounds("Magnet/Crossbar1")[0,2])
        sample = self.bounds("Sample/Holder")
        self.assertLess(self.bounds("Magnet/Pole0")[1,2],sample[0,2])
        self.assertGreater(self.bounds("Magnet/Pole1")[0,2],sample[1,2])

    def test_collection_tracks_only_displayed_volume(self):
        self.stage, _, scene = build("venturi_meter_fault_diagnosis")
        self.root_path = scene.bench.bench_path
        bench = scene.bench
        bench.set_state({"flow_l_min": 2.})
        self.assertEqual(bench.fill.ComputeVisibility(), "invisible")
        heights = []
        for ml in (100, 1000, 2000):
            bench.set_state({"instrument_records":[{"instrument":"volume_ml","value":ml}]})
            self.assertEqual(bench.fill.ComputeVisibility(), "inherited")
            heights.append(self.bounds("Collection/Liquid")[1,2])
        self.assertTrue(np.all(np.diff(heights)>0))
        self.assertLess(heights[-1], self.bounds("Collection/Wall")[1,2])
        bench.set_state({})
        self.assertEqual(bench.fill.ComputeVisibility(), "invisible")

    def test_circuit_insulation_has_clearance(self):
        from itertools import combinations
        from scipy.spatial import cKDTree
        from phybench.labkit import geometry
        from phybench.labkit.electrical import sample_path
        from phybench.tasks.circuit.assets import CircuitBench

        bench = CircuitBench(Usd.Stage.CreateInMemory(), "/World/Test", texture_dir=self.root)
        bench.m = bench._materials()
        with patch.object(geometry, "tube", wraps=geometry.tube) as tube:
            bench.build_wires()
        leads = [(sample_path(call.args[0], step=.0005),call.args[1]) for call in tube.call_args_list]
        self.assertEqual(len(leads),6)
        for (a,ra),(b,rb) in combinations(leads,2):
            # Include both sample intervals in the safety margin.
            self.assertGreater(cKDTree(a).query(b)[0].min(),ra+rb+.0005)

    def test_bundle_with_relocated_textures(self):
        result = export("michelson_refractivity_identification", self.root)
        self.assertGreaterEqual(result["textures"],3)
        self.stage = Usd.Stage.Open(str(self.root / (result["task"]+".usdc")))
        self.root_path = "/World/Experiments/" + result["task"] + "/Bench"
        a = self.bounds("OpticalPath/A").mean(axis=0)
        b = self.bounds("OpticalPath/B").mean(axis=0)
        np.testing.assert_allclose([a[1], b[0], a[2], b[2]],[-.02,-.20,.74,.74],atol=1e-6)
        np.testing.assert_allclose(self.bounds("Splitter/Plate").mean(axis=0),
                                   [b[0],a[1],a[2]],atol=1e-6)
