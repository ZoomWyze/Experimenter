"""USD instrument monitor using the existing calibrated image artwork.

Only the Isaac runtime calls sync: the lab never creates textures or host PNGs.
The model owns all values; this module maps acquired records to display pixels.
"""
import json
from pathlib import Path

class InstrumentPanel:
    camera = ([0., -3.6, 2.05], [0., -.85, 2.05])

    def __init__(self, stage, root):
        from pxr import Sdf, UsdGeom, UsdShade
        from phybench.labkit.usd import MaterialLibrary
        self.stage = stage
        self.root = root + "/InstrumentMonitor"
        self.last = None
        self.sequence = 0
        # Runtime products are relative to the project, never source assets or system temp.
        import tempfile
        parent = Path("runs") / "instrument-textures" / TASK_ID
        parent.mkdir(parents=True, exist_ok=True)
        self.directory = Path(tempfile.mkdtemp(prefix="capture-", dir=parent))
        self.path = self.directory / "screen_000000.png"
        mesh = UsdGeom.Mesh.Define(stage, self.root)
        mesh.CreatePointsAttr([(-1.2,-.85,1.30),(1.2,-.85,1.30),(1.2,-.85,2.80),(-1.2,-.85,2.80)])
        mesh.CreateFaceVertexCountsAttr([4])
        mesh.CreateFaceVertexIndicesAttr([0,1,2,3])
        mesh.CreateDoubleSidedAttr(True)
        uv = UsdGeom.PrimvarsAPI(mesh).CreatePrimvar("st", Sdf.ValueTypeNames.TexCoord2fArray, UsdGeom.Tokens.faceVarying)
        uv.Set([(0.,0.),(1.,0.),(1.,1.),(0.,1.)])
        materials = MaterialLibrary(stage, root+"/InstrumentLooks", lambda _: self.path.resolve().as_posix())
        material = materials.preview("Screen", (1,1,1), texture="screen", roughness=1.)
        UsdShade.MaterialBindingAPI.Apply(mesh.GetPrim()).Bind(material)
        self.texture = UsdShade.Shader(stage.GetPrimAtPath(root+"/InstrumentLooks/Screen/Texture"))
        self.surface = materials.shaders["Screen"]
        self.surface.GetInput("diffuseColor").DisconnectSource()
        self.surface.GetInput("diffuseColor").Set((0.,0.,0.))
        self.surface.GetInput("emissiveColor").ConnectToSource(self.texture.ConnectableAPI(), "rgb")
        self.mesh = mesh
        self.mesh.GetVisibilityAttr().Set(UsdGeom.Tokens.invisible)

    def show(self, view, state):
        from pxr import Sdf, UsdGeom
        if view == "overview":
            self.mesh.GetVisibilityAttr().Set(UsdGeom.Tokens.invisible)
            return
        records = state.get("instruments", {})
        record = records.get(view)
        key = json.dumps([view, record], sort_keys=True)
        if key != self.last:
            # A new neutral sequential filename prevents RTX's texture cache from reusing old readings.
            self.path = self.directory / f"screen_{self.sequence:06d}.png"
            render_instrument(self.path, view, record)
            self.texture.GetInput("file").Set(Sdf.AssetPath(self.path.resolve().as_posix()))
            self.sequence += 1
            self.last = key
        self.mesh.GetVisibilityAttr().Set(UsdGeom.Tokens.inherited)

TASK_ID = "friction"

def render_instrument(path, view, row):
    from PIL import Image, ImageDraw
    from .visual import render_angle_png, render_motion_png, _font
    if row is None:
        image=Image.new("RGB",(1600,1000),(10,18,29))
        ImageDraw.Draw(image).text((80,400),"Acquire an instrument reading first",font=_font(46),fill="white")
        image.save(path)
        return
    if view == "inclination_dial":
        render_angle_png(path, angle_deg=row["angle_deg"], capture_index=row["reading_id"], blur_px=0.)
    elif view in {"static_motion", "stroboscopic_motion"}:
        from .model import TRAVEL_LENGTH_M
        positions=row["position_m"]
        render_motion_png(path,times_s=row["t_s"],positions_m=positions,frame_count=10,
                          capture_index=row.get("trial_id",row.get("reading_id",0)), distance_max_m=TRAVEL_LENGTH_M,
                          blur_px=0., moving=row.get("moving"), mass_g=row.get("mass_g"),
                          commanded_angle_deg=row.get("commanded_angle_deg",row.get("angle_deg")))
    else:
        raise ValueError("Unknown instrument view")
