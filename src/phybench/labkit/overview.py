"""One consistent, apparatus-relative overview for Studio and publication USDs."""
from itertools import product

import numpy as np
from pxr import Gf, Usd, UsdGeom, UsdShade

from .usd import MaterialLibrary
from .instrument_rack import assemble_station


# Signed angle from the front of the bench, and elevation above the tabletop.
AZIMUTH = 18.
ELEVATION = 24.
LENS_RATIO = 1.47
FRAME_FILL = .90
_CORNERS = np.array(list(product((0., 1.), repeat=3)))
_BACKGROUND = {"TileWall", "BackWall", "Backboard", "Ground", "Background", "Floor",
               "BenchTop", "Shelf", "ShelfBracketL", "ShelfBracketR"}


def apparatus_points(stage, root_path):
    """Measure the initial assembly once. Exclude scenery and parked displays."""
    root = stage.GetPrimAtPath(root_path)
    bounds = UsdGeom.BBoxCache(Usd.TimeCode.Default(), ["default", "render"])
    points = []
    for prim in Usd.PrimRange(root):
        if not prim.IsA(UsdGeom.Gprim):
            continue
        name = prim.GetName()
        path = str(prim.GetPath())
        if (name in _BACKGROUND or "/Shelf/" in path or "/BackboardMounts/" in path
                or "/Environment/" in path and name != "LabRecord"):
            continue
        if UsdGeom.Imageable(prim).ComputeVisibility() == "invisible":
            continue
        box = bounds.ComputeWorldBound(prim).ComputeAlignedRange()
        # Idle indicators and replay markers can be parked below the deck.
        floor = -.1 if str(root_path).endswith("/resistivity_interface_identification") else .455
        if box.IsEmpty() or box.GetMax()[2] < floor:
            continue
        lo, hi = np.array(box.GetMin()), np.array(box.GetMax())
        points.append(lo + _CORNERS * (hi-lo))
    if not points:
        raise ValueError(f"No visible apparatus below {root_path}")
    return np.vstack(points)


def fit_overview(points, *, aspect=1.6, lens=LENS_RATIO):
    """Find the nearest distance and centre which fit the entire perspective hull."""
    az, el = np.deg2rad([AZIMUTH, ELEVATION])
    right = np.array([np.cos(az), np.sin(az), 0.])
    toward_eye = np.array([np.sin(az)*np.cos(el), -np.cos(az)*np.cos(el), np.sin(el)])
    basis = np.stack((right, np.cross(toward_eye, right), toward_eye))
    local = np.asarray(points) @ basis.T
    xy, z = local[:, :2], local[:, 2]
    slopes = FRAME_FILL / (2 * lens * np.array([1., aspect]))
    # Each point puts a lower and upper bound on the optical axis in camera
    # coordinates. Solve both dimensions analytically, without a search loop.
    lower = (xy + z[:, None]*slopes).max(axis=0)
    upper = (xy - z[:, None]*slopes).min(axis=0)
    distance = max(((lower-upper)/(2*slopes)).max(), z.max()+.05)
    centre = (lower + upper) / 2
    target_z = (z.min()+z.max()) / 2
    eye = np.r_[centre, distance] @ basis
    target = np.r_[centre, target_z] @ basis
    return eye.tolist(), target.tolist()


def overview_optics(camera):
    camera.CreateHorizontalApertureAttr(36.)
    camera.CreateVerticalApertureAttr(22.5)
    camera.CreateFocalLengthAttr(36.*LENS_RATIO)


def style_apparatus(stage, root_path):
    """Finish housings, not samples, encoded wires, switches or live signal materials."""
    root = stage.GetPrimAtPath(root_path)
    finishes = MaterialLibrary(stage, root_path+"/Presentation", str, quality="realtime")
    deck = finishes.preview("Deck", (.455,.492,.501), roughness=.54, metallic=.09)
    epoxy = finishes.preview("Porcelain", (.74,.77,.76), roughness=.64)
    neutral = finishes.preview("Horizon", (.79,.825,.835), roughness=.78)
    # Restrict palette edits to known non-scientific materials. Texture samplers,
    # including case roughness, stay attached to their original shaders.
    housing = {"Housing","MeterShell","InstrumentShell","NewInstrumentShell","MeterCase",
               "ResearchCase","InstrumentCase","Instrument","ThermostatBlue","CapacityCase",
               "ThermostatHousing","PrepCase","DistillationHousing","OpticsBlue","LCDFrame",
               "Optics","DisplayCase","InstrumentBlue","EquipmentCase"}
    for prim in list(Usd.PrimRange(root)):
        name = prim.GetName()
        if prim.IsA(UsdGeom.Gprim):
            if name in ("BenchTop","Worktop"):
                UsdShade.MaterialBindingAPI.Apply(prim).Bind(epoxy)
            elif name in ("Table","SupportDeck","OpticalBreadboard") or (
                name=="Base" and prim.GetParent().GetPath()==root.GetPath().AppendChild("Bench")):
                UsdShade.MaterialBindingAPI.Apply(prim).Bind(deck)
            elif name in ("Background","BackWall","Backboard","TileWall"):
                UsdShade.MaterialBindingAPI.Apply(prim).Bind(neutral)
            continue
        if not prim.IsA(UsdShade.Material) or name not in housing:
            continue
        shader = UsdShade.Shader(stage.GetPrimAtPath(str(prim.GetPath())+"/Surface"))
        if not shader:
            continue
        color = shader.GetInput("diffuseColor")
        if not color or color.HasConnectedSource():
            continue
        if name == "LCDFrame":
            rgb = (.028,.073,.102)
        elif name in {"MeterCase","InstrumentCase","ResearchCase","MeterShell","InstrumentShell"}:
            rgb = (.218,.276,.30)
        else:
            rgb = (.046,.127,.155)
        color.Set(Gf.Vec3f(*rgb))
    assemble_station(stage, root_path, apparatus_points(stage, root_path))
