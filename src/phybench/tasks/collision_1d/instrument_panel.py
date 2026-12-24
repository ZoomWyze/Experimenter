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

TASK_ID = "collision_1d"

def render_instrument(path, view, row):
    from PIL import Image, ImageDraw
    from .visual import render_mass_calibration_png, render_coast_png, _font
    if row is None:
        image=Image.new("RGB",(1600,1000),(10,18,29))
        ImageDraw.Draw(image).text((80,400),"Acquire an instrument reading first",font=_font(46),fill="white")
        image.save(path)
        return
    if view=="mass":
        render_mass_calibration_png(path,mass_g=row["mass_g"],measured_mass_kg=row["measured_mass_kg"],capture_index=row["reading_id"])
    elif view=="coast":
        render_coast_png(path,samples=row["samples"],mass_g=row["mass_g"],initial_velocity_m_s=row["initial_velocity_m_s"],capture_index=row["calibration_id"])
    elif view=="photogates":
        image=Image.new("RGB",(1600,1000),(10,18,29))
        draw=ImageDraw.Draw(image)
        draw.text((60,35),f"DOUBLE PHOTOGATES | trial {row['trial_id']}",font=_font(48,bold=True),fill="white")
        spacing = float(row["gate_spacing_m"])
        draw.text((60,105),f"Seconds relative to measured contact | beam spacing {spacing:g} m",font=_font(30),fill="white")
        # Proportional fonts do not align space-padded headings with numeric columns.
        for x, label in ((60, "Reading / cart / phase"), (510, "Beam 1"), (1050, "Beam 2")):
            draw.text((x,165),label,font=_font(38),fill="white")
        for index,event in enumerate(row["events"]):
            y=245+index*180
            identity = f"R{index + 1}  {event['vehicle_id'].upper()}  {event['phase']}"
            draw.text((60,y),identity,font=_font(34,bold=True),fill=(255,184,72))
            values=event.get("beam_times_s",[])
            if len(values)==2:
                for x,value in zip((510,1050),values):
                    draw.text((x,y),f"{value:+.6f}",font=_font(60,bold=True),fill="white")
            else:
                draw.text((510,y),"No complete crossing",font=_font(42),fill="white")
        image.save(path)
    else:
        raise ValueError("Unknown instrument view")
