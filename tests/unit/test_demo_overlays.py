"""Text-only regression tests for the investor-review demo overlay layers.

The formal scoring layouts are never modified here; each ``*_scene_demo.usda``
must reference its matching ``*_scene_layout.usda`` and add only a
DemoCamera and DemoLighting scope.  Overlays that introduce physics APIs or
hidden-truth constants are treated as regressions because they would change
scoring behaviour or leak the answer to the model.
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / "assets"

# IN_PROGRESS set from tests/unit/task_status.py — kept inline so this test
# does not pull in the phybench registry (pxr dependency) on the CPU layer.
IN_PROGRESS = {
    "batch_distillation_prep", "calorimeter_fault_diagnosis",
    "cantilever_elasticity_identification", "column_chromatography_prep",
    "conductometric_kinetics", "coupled_mode_identification",
    "damped_oscillator_identification", "double_slit_geometry_identification",
    "electrochemical_impedance_identification",
    "enzyme_inhibition_identification", "fruit_amino_acid_diagnosis",
    "hall_transport_identification", "hysteresis_memory_identification",
    "isotope_flux_identification",
    "michelson_refractivity_identification", "nmr_mixture_identification",
    "opamp_distortion_diagnosis", "photoelectric_effect_identification",
    "resistivity_interface_identification", "restriction_map_identification",
    "thermal_conductivity_identification", "venturi_meter_fault_diagnosis",
    "viscoelastic_recovery_identification",
}

FORBIDDEN_APIS = (
    "PhysicsRigidBodyAPI",
    "PhysicsCollisionAPI",
    "PhysicsMeshCollisionAPI",
    "PhysicsMassAPI",
    "PhysicsArticulationRootAPI",
    "PhysxSchema",
    "PhysxRobot",
)

ALLOWED_PRIMS = (
    "DemoCamera", "DemoLighting", "Sky", "Key", "Rim",
    "ReviewLayer", "Backdrop", "OverviewCamera", "CloseupCamera",
    "InstrumentsCamera", "Ground", "BackWall", "BenchCabinet", "Looks",
    "BackdropSurface", "BackdropShader", "BackdropBind",
    "FloorSurface", "FloorShader",
    "CabinetSurface", "CabinetShader", "HardwareSurface", "HardwareShader",
    "ToePlinth", "Bottom", "Top", "Back", "ProbeSupport",
    "DisplaySupport", "TopPlateSupport",
)

# Substrings that would hint at hidden-scoring parameters leaking into the
# demo layer.  Kept intentionally narrow so common material colours such as
# "0.5" do not trip.
TRUTH_PATTERNS = (
    re.compile(r"\bhidden_[A-Za-z_]+"),
    re.compile(r"\btruth_[A-Za-z_]+"),
    re.compile(r"\btolerance\s*=\s*[\d.]"),
    re.compile(r"\bsubstrate_concentration\s*="),
    re.compile(r"\bcarrier_density\s*="),
)


class DemoOverlayRegression(unittest.TestCase):
    def _demo_path(self, task: str) -> Path:
        return ASSETS / task / "layouts" / f"{task}_scene_demo.usda"

    def _formal_path(self, task: str) -> Path:
        return ASSETS / task / "layouts" / f"{task}_scene_layout.usda"

    def test_all_in_progress_tasks_have_demo_overlay(self):
        missing = sorted(t for t in IN_PROGRESS if not self._demo_path(t).exists())
        self.assertEqual(missing, [], f"IN_PROGRESS tasks missing demo overlays: {missing}")

    def test_overlay_structure_reference_and_additive_only(self):
        for task in sorted(IN_PROGRESS):
            path = self._demo_path(task)
            with self.subTest(task=task):
                text = path.read_text(encoding="utf-8")
                # Header
                self.assertTrue(text.startswith("#usda 1.0\n"), "missing USDA header")
                self.assertIn('defaultPrim = "World"', text)
                self.assertIn('metersPerUnit = 1', text)
                self.assertIn('upAxis = "Z"', text)
                # Reference composition
                ref_pattern = (
                    r"def Xform \"World\"\s*\(\s*"
                    r"references = @" + re.escape(task) + r"_scene_layout\.usda@</World>"
                )
                self.assertRegex(text, ref_pattern, "wrong reference target")
                self.assertTrue(self._formal_path(task).exists(), "formal layout missing")
                # Only additive prim names allowed
                prim_names = re.findall(r'def \w+ "([^"]+)"', text)
                for name in prim_names:
                    if name == "World":
                        continue
                    if re.fullmatch(r'(?:Side|Drawer|Door|Shelf|DrawerHandle|DoorHandle)\d+|(?:Drawer|Door)HandleMount\d+_[01]', name):
                        continue
                    self.assertIn(name, ALLOWED_PRIMS, f"unexpected prim {name!r} in demo overlay")
                # Physics APIs are strictly forbidden in overlays
                for api in FORBIDDEN_APIS:
                    self.assertNotIn(api, text, f"forbidden physics API {api} in overlay")

    def test_overlays_do_not_leak_hidden_truth(self):
        for task in sorted(IN_PROGRESS):
            text = self._demo_path(task).read_text(encoding="utf-8")
            with self.subTest(task=task):
                for pattern in TRUTH_PATTERNS:
                    self.assertIsNone(
                        pattern.search(text),
                        f"pattern {pattern.pattern} matched in overlay",
                    )

    def test_demo_matrix_is_valid_look_at_transform(self):
        # Each overlay must carry a numeric 4x4 transform, not a template
        # placeholder or NaN.
        numeric = re.compile(
            r"matrix4d xformOp:transform = "
            r"\(\s*\(\s*[-\d.eE+,\s-]+?\),\s*\(\s*[-\d.eE+,\s-]+?\),\s*"
            r"\(\s*[-\d.eE+,\s-]+?\),\s*\(\s*[-\d.eE+,\s-]+?\)\s*\)"
        )
        for task in sorted(IN_PROGRESS):
            text = self._demo_path(task).read_text(encoding="utf-8")
            with self.subTest(task=task):
                self.assertRegex(text, numeric, "camera matrix not numeric literal")
                self.assertNotIn("nan", text.lower())
                self.assertNotIn("None", text, "unsubstituted None left in overlay")


def _top_level_tuples(array_text: str) -> int:
    if not (array_text.startswith("(") and array_text.endswith(")")):
        return 0
    inner = array_text[1:-1].strip()
    count = 0
    depth = 0
    for c in inner:
        if c == "(":
            if depth == 0:
                count += 1
            depth += 1
        elif c == ")":
            depth -= 1
    return count


def _read_cube_extent(text: str, cube_name: str):
    """Return authored extent and actual transformed Cube z bounds."""
    m = re.search(rf'def Cube "{re.escape(cube_name)}"\s*(?:\([^)]*\)\s*)?\{{(.*?)\n        \}}', text, re.S)
    if not m:
        return "", None
    block = m.group(1)
    ext = re.search(r"float3\[\]\s+extent\s*=\s*(\[[^\]]+\])", block)
    tm = re.search(r"xformOp:translate\s*=\s*\(([^)]+)\)", block)
    sm = re.search(r"xformOp:scale\s*=\s*\(([^)]+)\)", block)
    if not (ext and tm and sm):
        return "", None
    t = [float(v) for v in tm.group(1).split(',')]
    scale = [float(v) for v in sm.group(1).split(',')]
    return ext.group(1), (t[2]-scale[2]/2, t[2]+scale[2]/2)


class PhysicalPlausibility(unittest.TestCase):
    """Guarantees the demo overlays don't reintroduce the pre-polish issues
    (invalid ``extent`` arity, floating cyclorama, bench hovering over a
    void) that made the previous assets physically implausible on camera.
    """

    def _demo(self, task: str) -> str:
        return (ASSETS / task / "layouts" / f"{task}_scene_demo.usda").read_text(encoding="utf-8")

    def test_cube_extents_are_two_vec3_bounds_and_geometry_is_scaled(self):
        for task in sorted(IN_PROGRESS):
            text = self._demo(task)
            for m in re.finditer(r'def Cube "(\w+)"\s*(?:\([^)]*\)\s*)?\{(.*?)\n        \}', text, re.S):
                name, block = m.group(1), m.group(2)
                with self.subTest(task=task, cube=name):
                    self.assertIn('double size = 1', block)
                    self.assertIn('float3[] extent = [(-0.5, -0.5, -0.5), (0.5, 0.5, 0.5)]', block)
                    self.assertIn('xformOp:scale', block)
                    self.assertNotIn('float2[] extent', block)

    def test_backwall_sits_on_ground(self):
        # A wall whose bottom z is above the ground's top z opens a black
        # seam in every rendered frame — a common failure of the pre-polish
        # cyclorama.
        for task in sorted(IN_PROGRESS):
            if task == "resistivity_interface_identification":
                continue  # outdoor terrain supplies its own ground plane
            text = self._demo(task)
            _, ground_z = _read_cube_extent(text, "Ground")
            _, wall_z = _read_cube_extent(text, "BackWall")
            self.assertIsNotNone(ground_z, f"{task}: missing Ground z extent")
            self.assertIsNotNone(wall_z, f"{task}: missing BackWall z extent")
            with self.subTest(task=task):
                self.assertLessEqual(
                    abs(wall_z[0] - ground_z[1]), 1e-3,
                    f"{task}: BackWall bottom z={wall_z[0]} not flush with ground top z={ground_z[1]}",
                )

    def test_bench_has_support_or_ground_contact(self):
        # The formal bench sits at world z=0.47 for indoor scenes. Without a
        # BenchCabinet (or explicit legs) the bench visibly hovers 47 cm
        # above the demo ground — the primary "违背物理世界" complaint.
        for task in sorted(IN_PROGRESS):
            if task == "resistivity_interface_identification":
                continue
            text = self._demo(task)
            from pxr import Usd, UsdGeom
            stage = Usd.Stage.Open(str(ASSETS/task/"layouts"/f"{task}_scene_demo.usda"))
            cabinet = stage.GetPrimAtPath('/World/Backdrop/BenchCabinet')
            self.assertEqual(cabinet.GetTypeName(), 'Xform')
            bounds = UsdGeom.BBoxCache(Usd.TimeCode.Default(), ['default']).ComputeWorldBound(cabinet).ComputeAlignedRange()
            with self.subTest(task=task):
                self.assertLessEqual(bounds.GetMin()[2], .001)
                self.assertGreaterEqual(bounds.GetMax()[2], .469)
                self.assertTrue(stage.GetPrimAtPath(str(cabinet.GetPath())+'/Drawer0'))
                self.assertTrue(stage.GetPrimAtPath(str(cabinet.GetPath())+'/DoorHandle0'))

    def test_no_dangling_material_reference(self):
        # material:binding and outputs:surface.connect must point to prims
        # that exist either in the demo overlay or in its referenced layout.
        demo_pattern = re.compile(r'(?:"|/)(\w+)(?:\.\w+)?\s*$')
        for task in sorted(IN_PROGRESS):
            text = self._demo(task)
            demo_prim_names = set(re.findall(r'def \w+ "(\w+)"', text))
            with self.subTest(task=task):
                for rel in re.finditer(r'rel material:binding = <[^>]*?/(\w+)>', text):
                    self.assertIn(rel.group(1), demo_prim_names,
                                  f"{task}: material:binding target {rel.group(1)} not defined")
                for conn in re.finditer(r'token outputs:surface\.connect = <[^>]*?/(\w+)/(\w+)\.outputs', text):
                    self.assertIn(conn.group(1), demo_prim_names,
                                  f"{task}: shader parent {conn.group(1)} not defined")
                    self.assertIn(conn.group(2), demo_prim_names,
                                  f"{task}: shader {conn.group(2)} not defined")


if __name__ == "__main__":
    unittest.main()
