"""Replay recorded optical displays using the same apparatus as live Studio."""
from __future__ import annotations

import numpy as np

from .isaac_scene import RefractionIsaacScene


def _quat_from_z(direction):
    vector = np.asarray(direction, dtype=float)
    vector /= max(float(np.linalg.norm(vector)), 1e-9)
    if vector[2] < -.999999:
        return np.array([0., 1., 0., 0.])
    quat = np.r_[1 + vector[2], np.cross([0., 0., 1.], vector)]
    return quat / max(float(np.linalg.norm(quat)), 1e-9)


class _ReplayContext:
    """Adapt the video recorder's primitives to the live scene's visual API."""
    quat_from_z = staticmethod(_quat_from_z)
    aliases = {'anodized': 'black', 'aluminum': 'steel', 'brass': 'amber', 'ivory': 'white',
               'rubber': 'black'}

    def __init__(self, recorder):
        from phybench.labkit.usd import MaterialLibrary
        self.recorder = recorder
        self.stage = recorder.stage
        self.materials = MaterialLibrary(self.stage, '/World/ReplayLooks', lambda _: '')

    def root(self, task):
        from pxr import UsdGeom
        path = '/World/Experiments/' + task
        UsdGeom.Xform.Define(self.stage, path)
        return path

    def _shape(self, kind, path, position, *args, **props):
        from pxr import UsdShade
        color = args[-1]
        obj = getattr(self.recorder, kind)(path, position, *args[:-1], self.aliases.get(color, color),
                    metallic=props.get('metallic', 0.), roughness=props.get('roughness', .45))
        if props.get('emissive', 0.) or props.get('opacity', 1.) < 1.:
            rgb = {'red': (.94,.10,.16), 'green': (.12,.88,.52), 'blue': (.08,.55,.95)}[color]
            strength = props.get('emissive', 0.)
            material = self.materials.preview('Signal' + str(len(self.materials.shaders)), rgb,
                       emissive=tuple(v * strength for v in rgb), opacity=props.get('opacity', 1.),
                       fractional=True)
            UsdShade.MaterialBindingAPI.Apply(self.stage.GetPrimAtPath(path)).Bind(material)
        return obj

    def box(self, path, position, scale, color, **props):
        return self._shape('box', path, position, scale, color, **props)

    def sphere(self, path, position, radius, color, **props):
        return self._shape('sphere', path, position, radius, color, **props)

    def cylinder(self, path, position, radius, height, color, orientation=None, **props):
        obj = self._shape('cylinder', path, position, radius, height, color, **props)
        if orientation is not None:
            obj.set_world_pose(np.asarray(position), orientation)
        return obj


def replay_states(runtime, episode):
    """Use exact saved displays; support older numerical coordinate episodes."""
    states = episode.get('render_replay')
    if states is not None:
        return states
    states = []
    for row in runtime.tool_results(episode, 'read_ray_points'):
        solution = {key: row[key] for key in ('wavelength_nm', 'incident_angle_deg',
                                             'total_internal_reflection')}
        solution['incident_side'] = row.get('incident_side', 'air_to_medium')
        for name in ('incident', 'reflected', 'transmitted'):
            points = row.get(name + '_points') or []
            solution[name + '_segment'] = [points[0], points[-1]] if len(points) >= 2 else None
        states.append({'laser_emitted': True, 'solution': solution})
    if not states and runtime.tool_results(episode, 'observe'):
        raise ValueError('This older visual episode has no saved ray geometry; use its captured RGB replay.')
    return states


def render_episode(runtime, episode):
    states = replay_states(runtime, episode)
    eye, target = (np.array([0.,0.,.47]) + (np.asarray(p) - [0.,0.,.47]) * .12 + [0.,0.,.0114]
                   for p in RefractionIsaacScene.overview_camera)
    recorder = runtime.RenderScene('Optical refraction', eye=eye, target=target)
    scene = RefractionIsaacScene(_ReplayContext(recorder))
    recorder.initialize()
    recorder.hold(16, 'Optical bench ready')
    for index, state in enumerate(states):
        scene.sync(state)
        solution = state['solution']
        recorder.hold(10, f'Optical observation {index + 1}',
                      f"{solution['wavelength_nm']} nm | i={solution['incident_angle_deg']:.1f} deg")
    recorder.hold(22, 'Optical model submitted')
    recorder.save()
    return recorder.frame_index


__all__ = ['render_episode']
