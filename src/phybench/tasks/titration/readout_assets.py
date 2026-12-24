"""Task-opted-in calibrated readout geometry for real-time RTX.

The burette display is shared with standard-solution preparation. Other benches
retain their existing geometry unless they explicitly inherit this mixin.
"""
import math
import numpy as np
from phybench.labkit import geometry as geo
from .assets import (TitrationBench, BURETTE_AXIS, BURETTE_OUTER_R,
                     MENISCUS_RISE_M, MAIN_TUBE_START_Z, burette_z)


class BuretteReadoutMixin:
    def _m(self):
        materials = super()._m()
        if self.quality == 'realtime':
            # A rear surface avoids nested translucent front/back layers turning
            # the clear titrant black in RTX; no concentration is encoded here.
            materials['titrant'] = self.materials.preview(
                'StandardTitrantReadout', (0., 0., 0.), roughness=1.,
                emissive=(.62, .69, .74))
            materials['meniscus'] = self.materials.preview(
                'StandardMeniscusOutline', (0., 0., 0.), roughness=1.)
        return materials


    def _titrant_mesh(self, reading_ml):
        if self.quality != 'realtime':
            return super()._titrant_mesh(reading_ml)
        bx, by = BURETTE_AXIS
        radius = BURETTE_OUTER_R - .00006
        theta = np.linspace(0., math.pi, 65)
        x = radius * np.cos(theta)
        y = radius * np.sin(theta)
        # The rear liquid silhouette and front outline share a concave edge.
        top = burette_z(reading_ml) + MENISCUS_RISE_M * (x / radius) ** 2
        low = np.column_stack((bx + x, by + y, np.full_like(x, MAIN_TUBE_START_Z + .007)))
        high = np.column_stack((bx + x, by + y, top))
        points = np.stack((low, high), axis=1).reshape(-1, 3)
        indices = np.array([[2*i, 2*i+1, 2*i+3, 2*i+2] for i in range(len(x)-1)])
        return geo.MeshData(points, np.full(len(x)-1, 4), indices.ravel(),
                            np.tile([0., -1., 0.], (len(points), 1)))


    def _meniscus_mesh(self, reading_ml):
        """Eye-level RTX outline, with its lowest edge at the displayed volume.

        An opaque closed bowl projects as a broad dark band in real-time RTX.
        Use a thin concave front outline for this task's reading close-up;
        the path-traced liquid surface retains the base bench geometry.
        """
        if self.quality != 'realtime':
            return super()._meniscus_mesh(reading_ml)
        bx, by = BURETTE_AXIS
        radius = BURETTE_OUTER_R * .88
        x = np.linspace(-radius, radius, 65)
        bottom = burette_z(reading_ml)
        z = bottom + MENISCUS_RISE_M * (x / radius) ** 2
        # Put the reading outline just ahead of the tube, avoiding transparent
        # shell blending. It is a display approximation, not additional data.
        y = by - BURETTE_OUTER_R - .00020
        low = np.column_stack((bx + x, np.full_like(x, y), z))
        high = low + np.array([0., 0., .00010])
        points = np.stack((low, high), axis=1).reshape(-1, 3)
        indices = np.array([[2*i, 2*i+1, 2*i+3, 2*i+2] for i in range(len(x)-1)])
        return geo.MeshData(points, np.full(len(x)-1, 4), indices.ravel(),
                            np.tile([0., -1., 0.], (len(points), 1)))



    def camera_view(self, view):
        eye, target = super().camera_view(view)
        if view == 'burette':
            eye[1] = target[1] - .09
        return eye, target


class TitrationReadoutBench(BuretteReadoutMixin, TitrationBench):
    # Align all seven segments on a conventional upright LCD grid.
    ph_digit_slant = 0.

    def _m(self):
        materials = super()._m()
        materials['lcd_segment'] = self.materials.preview(
            'ReadablePhSegments', (.005, .008, .006), roughness=1.)
        return materials
