"""Rebuildable photoelectric effect bench with photocell tube, light source, and meters."""
from __future__ import annotations

from phybench.labkit.asset_finish import author_apparatus_mesh
import math
import os
from pathlib import Path
from typing import Any

import numpy as np
from pxr import Gf, UsdGeom, UsdLux

from phybench.labkit import geometry as geo
from phybench.labkit.usd import MaterialLibrary, author_mesh, place, update_mesh
from phybench.labkit.instrument_face import InstrumentFace
from phybench.labkit.electrical import cable, socket

BENCH_ORIGIN = (0.0, 0.0, 0.47)
DISPLAY_CENTERS = {
    "light_source": (-0.48, -0.14, 0.32),
    "voltmeter": (0.12, -0.30, 0.16),
    "ammeter": (0.54, -0.30, 0.16),
}


class PhotoelectricEffectBench:
    """Physical bench: photocell tube, light source, voltage supply, meter displays."""

    def __init__(self, stage, root_path: str, *, texture_dir=None,
                 texture_resolver=None, quality="realtime"):
        self.surface_texture_dir = texture_dir
        self.surface_texture_resolver = texture_resolver or str
        self.stage, self.root_path = stage, root_path
        self.bench_path = root_path + "/Bench"
        UsdGeom.Xform.Define(stage, self.bench_path).AddTranslateOp().Set(
            Gf.Vec3d(*BENCH_ORIGIN)
        )
        self.materials = MaterialLibrary(stage, root_path + "/Looks", str, quality=quality)
        if texture_dir is not None:
            self.instrument_texture_dir = Path(texture_dir)
            self.instrument_texture_resolver = texture_resolver or str
        else:
            self.instrument_texture_dir = (
                Path(os.environ.get("PHYBENCH_STUDIO_CAPTURE_ROOT", "/tmp"))
                / "instrument-textures"
                / "photoelectric_effect_identification"
            )
            self.instrument_texture_resolver = str

    def _mesh(self, name, data, material):
        return author_apparatus_mesh(self, name, data, material)

    def box(self, name, center, size, mat):
        housing = name.endswith('/Case') or name in ('Supply/Body','Fluxmeter/Body','Workstation/Body','VoltageSupply/Body','LightSource/Body')
        radius = min(.008, min(size)/4) if housing else min(size)/8
        return self._mesh(name,place(geo.rounded_box(size,radius,corner_segments=8 if housing else 5),*center),mat)

    def build(self):
        m = self.materials
        table = m.preview("Table", (.035, .045, .055), roughness=.32)
        steel = m.brushed_metal("Steel", (.52, .57, .62), metallic=.8, roughness=.25)
        blue = m.plastic_shell("Instrument", (.03, .15, .30), roughness=.35)
        black = m.preview("OpticalBlack", (.008, .010, .012), roughness=.25)
        white = m.preview("Screen", (.88, .88, .82), roughness=.7)
        violet = m.preview("LightGlow", (.30, .02, .65), emissive=(2.0, .01, 3.0))
        gold = m.preview("Markings", (.95, .70, .12), metallic=.2)
        copper = m.preview("Copper", (.72, .45, .20), metallic=.7, roughness=.3)

        self.light_material = violet

        # Table and base frame
        self.box("Table", (0, 0, .025), (1.65, .90, .05), table)
        self.box("Rail", (0, .02, .09), (1.45, .08, .035), steel)

        from phybench.labkit.laboratory import instrument_base
        instrument_base(self, 1.65,.90,.05)
        # Light source housing (left side)
        self.box("LightSource/Body", (-.62, 0, .30), (.24, .22, .22), blue)
        self.box("LightSource/Collar", (-.4725, 0, .30), (.055, .12, .12), steel)
        self.box("LightSource/DisplayHousing", (-.48, -.105, .32), (.23, .05, .18), blue)

        # Light beam path
        beam_path = np.array([(-.445, 0, .30), (-.12, 0, .30), (.05, 0, .30)])
        self._mesh("LightSource/Beam", geo.tube(beam_path, .008, segments=12), violet)

        # Photocell tube (~10 cm, cylindrical)
        tube_path = np.array([(.05, 0, .30), (.20, 0, .30)])
        self._mesh("Photocell/Tube", geo.tube(tube_path, .04, segments=16), black)
        self.box("Photocell/Cathode", (.08, 0, .30), (.015, .06, .06), copper)
        self.box("Photocell/Anode", (.17, 0, .30), (.015, .06, .06), steel)

        from phybench.labkit.precision_hardware import collar, fluted_drum
        for j,x in enumerate((.054,.180)):
            self._mesh(f"Photocell/Ferrule{j}",place(collar(.040,.045,.014),
                       x,0,.30,rotations=(("y",90),)),steel)
        self._mesh("LightSource/Baffle",place(collar(.016,.044,.047),
                   -.445,0,.30,rotations=(("y",90),)),black)
        self._mesh("LightSource/FilterRing",place(collar(.044,.048,.008),
                   -.423,0,.30,rotations=(("y",90),)),steel)
        # Voltage supply
        self.box("VoltageSupply/Body", (.12, .15, .20), (.18, .10, .12), blue)
        self._mesh("VoltageSupply/Knob",place(fluted_drum(.021,.038),.12,.15,.26),black)
        self._mesh("VoltageSupply/Trim",place(collar(.023,.029,.003),.12,.15,.26),gold)

        # Supports align with the actual housing footprint.
        for label,x,y,z in (("Source",-.62,0,.19),("Tube",.125,0,.26),
                            ("Supply",.12,.15,.14)):
            bottom = .05 if label == "Supply" else .1075
            self.box(label+"/Support",(x,y,(z+bottom)/2),(.08,.08,z-bottom),steel)
            if label != "Supply":
                self.box(label+"/Shoe",(x,.02,.06125),(.12,.12,.0225),black)
        # Instrument display faces
        self.faces = {}
        for view, title in (
            ("light_source", "LIGHT SOURCE"),
            ("voltmeter", "VOLTMETER"),
            ("ammeter", "AMMETER"),
        ):
            self.faces[view] = InstrumentFace(
                self, view, DISPLAY_CENTERS[view],
                .22 if view == "light_source" else .30,
                title, ("NO SAMPLE",), emissive=True,
            )

        # Voltmeter housing
        self.box("Voltmeter/Housing", (.12, -.25, .16), (.34, .06, .21), blue)
        # Ammeter housing
        self.box("Ammeter/Housing", (.54, -.25, .16), (.34, .06, .21), blue)

        for label,x in (("Voltmeter",.12),("Ammeter",.54)):
            self.box(label+"/Base",(x,-.25,.0525),(.30,.055,.005),black)

        # Exterior insulated feedthroughs; ammeter in series, voltmeter across
        # the photocell. These visual leads do not alter the scientific model.
        red = m.preview("LeadRed", (.52,.018,.012), roughness=.62)
        insulation = m.preview("LeadBlack", (.012,.015,.018), roughness=.65)
        nodes = dict(anode=(.17,.045,.306), cathode=(.08,-.045,.306),
                     sp=(.17,.17,.266), sn=(.07,.17,.266),
                     ap=(.60,-.25,.271), an=(.48,-.25,.271),
                     vp=(.18,-.25,.271), vn=(.06,-.25,.271))
        for name,point in nodes.items():
            if name in ("anode","cathode"):
                self.box("Photocell/Feedthrough"+name,
                         (point[0],point[1],.295),(.012,.036,.022),black)
            socket(self,"Terminals/"+name,point,steel)
        routes = [
            ("Anode","anode","ap",red,[(.25,.045,.306),(.30,.045,.052),
             (.30,-.12,.052),(.60,-.12,.052),(.60,-.18,.285)]),
            ("SupplyPositive","an","sp",red,[(.48,-.18,.285),(.48,-.12,.052),
             (.48,.28,.052),(.17,.28,.052),(.17,.23,.280)]),
            ("Cathode","cathode","sn",insulation,[(.02,-.06,.306),
             (-.06,-.08,.052),(-.06,.30,.052),(.07,.30,.052),(.07,.23,.280)]),
            ("VoltagePositive","anode","vp",red,[(.23,.08,.318),
             (.27,.08,.058),(.27,-.15,.058),(.18,-.15,.058),(.18,-.19,.285)]),
            ("VoltageNegative","cathode","vn",insulation,[(.02,-.08,.318),
             (-.02,-.10,.052),(-.02,-.17,.052),(.06,-.17,.052),(.06,-.19,.285)]),
        ]
        for name,start,end,material,guides in routes:
            cable(self,"Wiring/"+name,[nodes[start],*guides,nodes[end]],material)

        # Scale markings on the table
        for i in range(11):
            x = -.50 + i * .10
            self.box(f"Table/Scale{i}", (x, -.35, .05025), (.002, .015, .0005), gold)

        # Lighting
        UsdLux.DomeLight.Define(self.stage, self.root_path + "/Sky").CreateIntensityAttr(700)
        light = UsdLux.RectLight.Define(self.stage, self.root_path + "/Softbox")
        light.CreateIntensityAttr(1900)
        light.CreateWidthAttr(1.5)
        light.CreateHeightAttr(1.0)
        UsdGeom.Xformable(light).AddTranslateOp().Set(Gf.Vec3d(0, -.55, 1.65))

        self.set_state({})
        return self

    def set_state(self, state: dict[str, Any]):
        displayed = state.get("displayed") or []
        latest = {r.get("instrument"): r for r in displayed}

        # Update light source display with current frequency
        freq_display = latest.get("frequency_Hz", {}).get("value", 5.0)
        freq_Hz = float(freq_display) * 1e14
        # Convert frequency to approximate wavelength for color
        wavelength_nm = 3e17 / freq_Hz if freq_Hz > 0 else 600

        # Map wavelength to RGB for the light glow
        if wavelength_nm < 400:
            color = (.20, .02, .60)
        elif wavelength_nm < 450:
            t = (wavelength_nm - 400) / 50
            color = (.20 + .10 * t, .02, .60 - .20 * t)
        elif wavelength_nm < 500:
            t = (wavelength_nm - 450) / 50
            color = (.30 - .10 * t, .02 + .40 * t, .40 - .20 * t)
        elif wavelength_nm < 550:
            t = (wavelength_nm - 500) / 50
            color = (.20, .42 + .30 * t, .20 - .10 * t)
        elif wavelength_nm < 600:
            t = (wavelength_nm - 550) / 50
            color = (.20 + .80 * t, .72 - .40 * t, .10)
        else:
            color = (1.0, .32, .01)

        self.materials.set_preview_color("LightGlow", color, emissive=(
            color[0] * 3.0, color[1] * 3.0, color[2] * 3.0))

        self.faces["light_source"].set((
            f"freq = {float(freq_display):.2f} x10^14 Hz",
            f"lambda ~ {wavelength_nm:.0f} nm",
            f"intensity = {float(latest.get('intensity',{}).get('value',state.get('intensity',1.))):.2f} relative",
        ))

        # Update voltmeter display
        vs_display = latest.get("bias_V", {}).get("value", 0.0)
        self.faces["voltmeter"].set((
            f"Bias = {float(vs_display):.2f} V",
            "resolution 0.01 V",
            "retarding voltage",
        ))

        # Update ammeter display (latest photocurrent reading)
        current_display = latest.get("photocurrent", {}).get("value", 0.0)
        self.faces["ammeter"].set((
            f"I = {float(current_display):.3f} nA",
            "resolution 0.001",
            "photocurrent",
        ))

    def camera_view(self, view):
        if view == "overview":
            return ([1.55, -1.70, 1.48], [0, .02, .82])
        if view == "light_source":
            return self.faces["light_source"].camera(origin=(0, 0, .47))
        if view == "voltmeter":
            return self.faces["voltmeter"].camera(origin=(0, 0, .47))
        if view == "ammeter":
            return self.faces["ammeter"].camera(origin=(0, 0, .47))
        raise ValueError(f"unknown photoelectric effect camera view: {view}")


__all__ = ["BENCH_ORIGIN", "PhotoelectricEffectBench"]

PhotoelectricEffectIdentificationBench = PhotoelectricEffectBench
