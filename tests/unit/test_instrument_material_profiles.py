"""Live display emission and optical geometry contracts, without an RTX claim."""
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image
from pxr import Usd, UsdGeom

from phybench.labkit.instrument_face import InstrumentFace
from phybench.labkit.usd import MaterialLibrary, author_mesh


class FaceBench:
    def __init__(self, directory, quality):
        self.stage = Usd.Stage.CreateInMemory()
        self.materials = MaterialLibrary(self.stage, '/World/Looks', str, quality=quality)
        self.instrument_texture_dir = Path(directory)

    def _mesh(self, name, data, material):
        return author_mesh(self.stage, '/World/Bench/' + name, data, material)


class InstrumentMaterialProfiles(unittest.TestCase):
    def test_cuvette_solid_has_closed_edges_and_expected_glass_volume(self):
        from collections import Counter
        from phybench.labkit.geometry import rectangular_vessel
        mesh = rectangular_vessel((.012, .012, .04), .001)
        edges = Counter()
        volume = 0.0
        for face in mesh.points[mesh.indices].reshape(-1, 4, 3):
            for i in range(4):
                a, b = tuple(face[i]), tuple(face[(i+1) % 4])
                edges[tuple(sorted((a, b)))] += 1
            for a, b, c in ((face[0], face[1], face[2]), (face[0], face[2], face[3])):
                volume += np.dot(a, np.cross(b, c)) / 6
        self.assertEqual(set(edges.values()), {2})
        self.assertAlmostEqual(volume, .012*.012*.04 - .010*.010*.039, places=12)

    def test_live_pixels_update_diffuse_and_emission_together_in_both_profiles(self):
        for quality, gain in [('realtime', .16), ('pathtraced', .22)]:
            with self.subTest(quality=quality), tempfile.TemporaryDirectory() as folder:
                bench = FaceBench(folder, quality)
                face = InstrumentFace(bench, 'Meter', (0, 0, 0), .2, 'VOLTAGE', ['1.250 V'], emissive=True)
                first = face.file_input.Get().path
                self.assertEqual(first, face.emission_file_input.Get().path)
                scale = bench.stage.GetPrimAtPath('/World/Looks/MeterDisplay/EmissionTexture').GetAttribute('inputs:scale').Get()
                np.testing.assert_allclose(scale, (gain, gain, gain, 1))
                with Image.open(first) as image:
                    pixels = np.asarray(image)
                    # Check both paper and ink inside the actual reading area.
                    body = pixels[160:490, 40:984, 1]
                    self.assertGreater(np.median(body), 235)
                    self.assertGreater(np.count_nonzero(body < 65), 2500)
                    self.assertGreater(np.median(pixels[:120,:,1]), 210)
                face.set(['2.500 V'])
                self.assertNotEqual(first, face.file_input.Get().path)
                self.assertEqual(face.file_input.Get(), face.emission_file_input.Get())
                self.assertTrue(Path(first).is_file())  # immutable old observation
                path = face.file_input.Get()
                face.set(['2.500 V'])
                self.assertEqual(path, face.file_input.Get())

    def test_passive_label_stays_passive_and_dark_waveform_keeps_channel_colours(self):
        from phybench.tasks.opamp_distortion_diagnosis.assets import ScopeFace
        with tempfile.TemporaryDirectory() as folder:
            bench = FaceBench(folder, 'realtime')
            label = InstrumentFace(bench, 'Label', (0, 0, 0), .2, 'LABEL', ['SAMPLE'])
            self.assertFalse(bench.materials.shaders['LabelDisplay'].GetInput('emissiveColor').HasConnectedSource())
            with Image.open(label.file_input.Get().path) as image:
                self.assertGreater(np.median(np.asarray(image)[:, :, 1]), 200)
            scope = ScopeFace(bench, 'Scope', (0, 0, 0), .2, 'SCOPE', [], emissive=True, image_theme='dark')
            scope.set({'waveform': {'input_v': [0, .1, 0], 'output_v': [1, -1, 1]}, 'text': ['1 kHz']})
            with Image.open(scope.file_input.Get().path) as image:
                colours = np.asarray(image)
                self.assertTrue(np.any(np.all(colours == (255, 255, 0), axis=2)))
                self.assertTrue(np.any(np.all(colours == (0, 255, 255), axis=2)))
            self.assertEqual(scope.file_input.Get(), scope.emission_file_input.Get())

    def test_glass_profile_keeps_optical_depth_independent_of_liquid(self):
        for quality in ('realtime', 'pathtraced'):
            stage = Usd.Stage.CreateInMemory()
            materials = MaterialLibrary(stage, '/Looks', str, quality=quality)
            materials.glass_window('Glass', depth=.0012)
            materials.liquid('Water', (.93, .96, 1), depth=.02)
            glass = materials.shaders['Glass']
            self.assertEqual(glass.GetInput('thin_walled').Get(), quality == 'realtime')
            self.assertAlmostEqual(glass.GetInput('depth').Get(), .0012)
            if quality == 'pathtraced':
                self.assertAlmostEqual(materials.shaders['Water'].GetInput('depth').Get(), .02)

    def test_protein_cuvette_is_open_with_one_millimetre_walls(self):
        from phybench.tasks.protein_working_solution_prep.assets import ProteinWorkingSolutionPrepBench
        for quality in ('realtime', 'pathtraced'):
            with tempfile.TemporaryDirectory() as folder:
                stage = Usd.Stage.CreateInMemory()
                bench = ProteinWorkingSolutionPrepBench(stage, '/World/Protein', texture_dir=folder, quality=quality).build()
                mesh = UsdGeom.Mesh(stage.GetPrimAtPath(bench.bench_path + '/Spectrophotometer/Cuvette'))
                points = np.asarray(mesh.GetPointsAttr().Get()) - [-.015, .12, .205]
                # No glass above the floor inside the 10 x 10 mm optical cavity.
                cavity = (np.abs(points[:, 0]) < .0048) & (np.abs(points[:, 1]) < .0048) & (points[:, 2] > -.0189)
                self.assertFalse(cavity.any())
                np.testing.assert_allclose(np.asarray(mesh.GetExtentAttr().Get()),
                                           [[-.021, .114, .185], [-.009, .126, .225]], atol=1e-7)


if __name__ == '__main__':
    unittest.main()
