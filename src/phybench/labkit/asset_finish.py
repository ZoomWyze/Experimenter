"""Opt-in housing finish. Scientific meshes, labels and terminal positions are unchanged."""
from pathlib import Path
import tempfile

import numpy as np
from pxr import Gf, Sdf, UsdGeom, UsdShade, Vt

from . import geometry as geo
from .surface_textures import ensure_shell_textures, SHELL_TILE_METRES
from .usd import MaterialLibrary, author_mesh, place


def author_apparatus_mesh(bench, name, data, material, **kwargs):
    """Finish explicitly named opaque cases; retain original points and topology.

    Face-varying metric UVs avoid sharing coordinates across orthogonal faces.
    Existing authored UVs and colour textures take precedence. No generic
    treatment of Body: vessels, live samples and optical parts use that name.
    """
    path = bench.bench_path + '/' + name
    mesh = author_mesh(bench.stage, path, data, material, **kwargs)
    if not name.endswith('/Case') or material is None:
        return mesh
    shader = UsdShade.Shader(bench.stage.GetPrimAtPath(str(material.GetPath()) + '/Surface'))
    if not shader or shader.GetIdAttr().Get() != 'UsdPreviewSurface':
        return mesh
    if shader.GetInput('diffuseColor').HasConnectedSource():
        return mesh
    opacity = shader.GetInput('opacity')
    if opacity and (opacity.HasConnectedSource() or opacity.Get() < 1):
        return mesh
    lo, hi = data.points.min(axis=0), data.points.max(axis=0)
    w, d, h = hi-lo
    if min(w, d, h) < .025:
        return mesh
    if data.uvs is None:
        coords = []
        offset = 0
        for count in data.counts:
            ids = data.indices[offset:offset+count]
            normal = data.normals[ids].mean(axis=0)
            axes = [axis for axis in range(3) if axis != np.argmax(abs(normal))]
            coords.extend((data.points[ids][:, axes]-lo[axes])/SHELL_TILE_METRES)
            offset += count
        uv = UsdGeom.PrimvarsAPI(mesh).CreatePrimvar('st', Sdf.ValueTypeNames.TexCoord2fArray,
                                                  UsdGeom.Tokens.faceVarying)
        uv.Set(Vt.Vec2fArray.FromNumpy(np.asarray(coords, dtype=np.float32)))
    roughness = shader.GetInput('roughness')
    if not roughness.HasConnectedSource():
        if not hasattr(bench, '_surface_finishes'):
            directory = getattr(bench, 'surface_texture_dir', None) or getattr(bench, 'instrument_texture_dir', None)
            directory = Path(directory) if directory else Path(tempfile.gettempdir())/'phybench-surface-finishes'
            files = ensure_shell_textures(directory)
            resolver = getattr(bench, 'surface_texture_resolver', None) or getattr(bench, 'instrument_texture_resolver', str)
            bench._surface_finishes = MaterialLibrary(bench.stage, bench.root_path+'/Looks/SurfaceFinishes',
                lambda key: resolver(files[key]), quality=bench.materials.quality)
        def value(key, default):
            inp = shader.GetInput(key)
            return inp.Get() if inp and inp.Get() is not None else default
        finish = bench._surface_finishes.plastic_shell(material.GetPrim().GetName(),
            tuple(value('diffuseColor', (.16,.18,.20))), roughness=.46,
            metallic=value('metallic', 0), clearcoat=min(value('clearcoat', 0), .12),
            roughness_texture='instrument_shell_roughness', wrap='repeat')
        UsdShade.MaterialBindingAPI(mesh).Bind(finish)
    # Recess outline and fasteners fit within the existing bezel margin.
    metal = bench.materials.brushed_metal('HousingFasteners', roughness=.4)
    trim = bench.materials.rubber_foot('HousingSeam')
    for i, (x,z) in enumerate(((lo[0]+.0035,lo[2]+.0035),(hi[0]-.0035,lo[2]+.0035),
                               (lo[0]+.0035,hi[2]-.0035),(hi[0]-.0035,hi[2]-.0035))):
        author_mesh(bench.stage, path+f'/Finish/Screw{i}', place(geo.lathe(
            [(0,0),(.0012,0),(.0012,.0006),(0,.0006)],segments=16),
            x,lo[1]-.0001,z,rotations=(('x',90),)),metal)
    for i in range(6):
        author_mesh(bench.stage,path+f'/Finish/Vent{i}',place(geo.rounded_box(
            (.0006,d*.45,h*.018),.00015),hi[0]+.0001,(lo[1]+hi[1])/2,
            (lo[2]+hi[2])/2+h*(.20-i*.055)),trim)
    return mesh
