"""Rebuildable RTX bench for a thermal conductivity experiment."""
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
from .model import ROD_LENGTH_MM, ROD_DIAMETER_MM, THERMOCOUPLE_POSITIONS_MM, AMBIENT_TEMPERATURE_C

BENCH_ORIGIN = (0.0, 0.0, 0.47)
DISPLAY_CENTERS = {
    "heater": (-0.48, -0.14, 0.32),
    "temperature_values": (-0.30, -0.40, 0.16),
    "temperature_values_2": (0.10, -0.40, 0.16),
    "thermocouple_array": (0.45, 0.15, 0.48),
    "power_meter": (0.50, -0.40, 0.16),
}


class ThermalConductivityBench:
    def __init__(self, stage, root_path: str, *, texture_dir=None,
                 texture_resolver=None, quality="realtime"):
        self.surface_texture_dir = texture_dir
        self.surface_texture_resolver = texture_resolver or str
        self.stage = stage
        self.root_path = root_path
        self.bench_path = root_path + "/Bench"
        UsdGeom.Xform.Define(stage, self.bench_path).AddTranslateOp().Set(Gf.Vec3d(*BENCH_ORIGIN))
        self.materials = MaterialLibrary(stage, root_path + "/Looks", str, quality=quality)
        if texture_dir is not None:
            self.instrument_texture_dir = Path(texture_dir)
            self.instrument_texture_resolver = texture_resolver or str
        else:
            self.instrument_texture_dir = Path(
                os.environ.get("PHYBENCH_STUDIO_CAPTURE_ROOT", "/tmp")
            ) / "instrument-textures" / "thermal_conductivity_identification"
            self.instrument_texture_resolver = str

    def _mesh(self, name, data, material):
        return author_apparatus_mesh(self, name, data, material)

    def box(self, name, center, size, mat):
        return self._mesh(name, place(geo.rounded_box(size, min(size) / 8), *center), mat)

    def build(self):
        m = self.materials
        table = m.preview("Table", (.035, .045, .055), roughness=.32)
        steel = m.preview("Steel", (.52, .57, .62), metallic=.8, roughness=.25)
        blue = m.preview("Instrument", (.03, .15, .30), roughness=.35)
        copper = m.preview("Copper", (.72, .45, .20), metallic=.9, roughness=.15)
        red = m.preview("HeaterGlow", (.65, .02, .01), emissive=(0.0, .01, .005))
        silver = m.preview("Thermocouple", (.75, .75, .78), metallic=.7, roughness=.2)
        yellow = m.preview("Insulation", (.85, .75, .20), roughness=.6)
        white = m.preview("Scale", (.9, .9, .82))

        self.heater_material = red
        self.copper_material = copper

        # Table and rail
        self.box("Table", (0, 0, .025), (1.65, .90, .05), table)
        self.box("Rail", (0, .02, .09), (1.45, .08, .035), steel)

        # Heater block at x=0 end
        self.box("Heater/Body", (-.20, 0, .30), (.18, .22, .22), blue)
        self.box("Heater/Element", (-.105, 0, .30), (.010, .12, .12), red)
        self.box("Heater/DisplayHousing", (-.48, -.105, .32), (.23, .05, .18), blue)

        # The 200 mm rod is centred between the hot and cold faces.
        rod_length = ROD_LENGTH_MM * 1e-3  # 0.2 m
        rod_radius = ROD_DIAMETER_MM * 1e-3 / 2  # 0.010 m
        rod_center_x = 0.0
        rod_path = np.array([
            (rod_center_x - rod_length / 2, 0, 0.30),
            (rod_center_x + rod_length / 2, 0, 0.30),
        ])
        self.rod_mesh = self._mesh("Rod", geo.tube(rod_path, rod_radius, segments=16), copper)

        # Insulation around rod
        self.box("Insulation/Left", (0, .026, .30), (.20, .02, .05), yellow)
        self.box("Insulation/Right", (0, -.026, .30), (.20, .02, .05), yellow)

        # Thermocouple probes at 5 positions along the rod
        from phybench.labkit.electrical import rounded_route
        cable = m.preview("ThermocoupleJacket", (.045,.125,.14), roughness=.6)
        self.box("Harness/Header", (0,.16,.385), (.24,.026,.035), blue)
        for j,x in enumerate((-.09,.09)):
            self.box(f"Harness/Post{j}",(x,.16,.20875),(.018,.018,.3175),steel)
        self.tc_probes = []
        for i, pos_mm in enumerate(THERMOCOUPLE_POSITIONS_MM):
            x = -rod_length / 2 + pos_mm * 1e-3
            probe = self.box(
                f"Thermocouple/Probe{i}", (x, 0, 0.355), (.003, .003, .10), silver
            )
            self.tc_probes.append(probe)
            route = [(x,0,.405),(x,0,.428),(x,.068,.414),(x,.125,.385),(x,.147,.385)]
            self._mesh(f"Harness/Lead{i}",geo.tube(rounded_route(route,.018),.0017),cable)
            self._mesh(f"Harness/Boot{i}",geo.tube([(x,0,.401),(x,0,.412)],.003),yellow)
        trunk = [(.12,.16,.385),(.193,.16,.385),(.245,.18,.416),(.266,.18,.48),(.29,.18,.48)]
        self._mesh("Harness/Trunk",geo.tube(rounded_route(trunk,.030),.006),cable)

        # Cold end heat sink at x=L
        self.box("HeatSink/Body", (.19, 0, .30), (.18, .22, .22), steel)
        for fin_i in range(5):
            z = .20 + fin_i * .05
            self.box(f"HeatSink/Fin{fin_i}", (.205, 0, z), (.19, .28, .005), steel)

        for label,x in (("Heater",-.20),("Sink",.19)):
            self.box(label+"/Support",(x,0,.14875),(.12,.08,.0825),steel)
            self.box(label+"/Shoe",(x,.02,.06125),(.16,.14,.0225),blue)
        for x in (-.07,.07):
            self.box("RodSupportLeft" if x<0 else "RodSupportRight",(x,0,.19875),(.015,.04,.1825),steel)
        # Instrument faces
        self.faces = {}
        for view, title in (
            ("heater", "HEATER"),
            ("thermocouple_array", "THERMOCOUPLES"),
            ("power_meter", "POWER METER"),
            ("temperature_values", "TEMPERATURE degC"),
            ("temperature_values_2", "TEMPERATURE degC"),
        ):
            cx, cy, cz = DISPLAY_CENTERS[view]
            width = .22 if view == 'heater' else .30
            if view != 'heater':
                # Display quad faces -Y; recess its housing behind that face.
                self.box(view+'/Case', (cx,cy+.032,cz), (width+.02,.06,width/2+.02), blue)
            bottom = .23 if view == 'heater' else cz-(width/2+.02)/2
            self.box(view+'/Stand', (cx,cy+.032,(.05+bottom)/2),
                     (.035,.035,bottom-.05), steel)
            self.box(view+'/Foot', (cx,cy+.032,.0575), (.12,.09,.015), blue)
            self.faces[view] = InstrumentFace(
                self, view, DISPLAY_CENTERS[view],
                .30 if view != "heater" else .22,
                title, ("NO SAMPLE",),
             emissive=True)

        from phybench.labkit.laboratory import instrument_base, signal_lead
        instrument_base(self, 1.65,.90,.05)
        signal_lead(self, "HeaterPower", [
            (-.29,0,.30),(-.36,0,.30),(-.39,-.012,.32),(-.43,-.012,.32),(-.43,-.08,.32)],
            radius=.004,color=(.29,.064,.037))
        for j,x in enumerate((-.30,.10,.50)):
            signal_lead(self, f"Data{j}",[
                (x,-.338,.16),(x,-.303,.16),(x,-.272,.053),
                (x-.045,-.245,.065),(x-.045,-.195,.065)],color=(.03,.08,.095))
        self.box("Harness/Hub",(.10,-.165,.075),(.94,.06,.05),blue)
        # Scale markings along the rod
        self.box('Rod/ScaleBacking', (0,.004,.24), (.22,.005,.03), steel)
        for i in range(11):
            x = -rod_length / 2 + i * rod_length / 10
            self.box(f"Rod/Scale{i}", (x, 0, .24), (.008, .003, .020), white)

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

        power = state.get("power_W", latest.get("power_W", {}).get("value", 0))
        steady = state.get("steady_state", False)

        # Update heater glow based on power
        glow_intensity = min(3.0, float(power) / 20.0 * 3.0) if power else 0.0
        self.materials.set_preview_color(
            "HeaterGlow",
            (.65, .02, .01),
            emissive=(glow_intensity, .01, .005),
        )

        # Update heater face
        self.faces["heater"].set((
            f"P = {float(power):.1f} W",
            f"steady: {'YES' if steady else 'NO'}",
            "heater control",
        ))

        meter_power=latest.get("power_W",{}).get("value",0)
        # Update power meter face
        self.faces["power_meter"].set((
            f"P = {float(meter_power):.1f} W",
            "resolution: 0.1 W",
            "power readout",
        ))

        # Update thermocouple array face
        temps = [r for r in displayed if r.get("instrument") == "temperature_C"]
        positions = [r for r in displayed if r.get("instrument") == "position_mm"]
        if temps:
            temp_values = [float(r.get("value", 0)) for r in temps[-5:]]
            pos_values = [float(r["position_mm"]) for r in temps[-5:]]
            lines=[f"{x:.0f} mm: {v:.1f} C" for x,v in zip(pos_values,temp_values)]
            self.faces["temperature_values"].set(lines[:3])
            self.faces["temperature_values_2"].set(lines[3:]+["resolution 0.1 C"])
            self.faces["thermocouple_array"].set_plot(
                pos_values, temp_values,
                x_label="position (mm)",
                y_label="temperature (degC)",
                caption=f"P = {float(meter_power):.1f} W  T_amb = {AMBIENT_TEMPERATURE_C:.1f} degC",
                x_range=(0.0, ROD_LENGTH_MM),
                y_range=(
                    min(AMBIENT_TEMPERATURE_C, min(temp_values) - 5) if temp_values else 0,
                    max(temp_values) + 10 if temp_values else 100,
                ),
            )
        else:
            self.faces["temperature_values"].set(("NO SAMPLE",))
            self.faces["temperature_values_2"].set(("NO SAMPLE",))
            self.faces["thermocouple_array"].set_plot(
                [], [],
                x_label="position (mm)",
                y_label="temperature (degC)",
                caption="no thermocouple reading",
                x_range=(0.0, ROD_LENGTH_MM),
                y_range=(0.0, 100.0),
            )

    def camera_view(self, view):
        if view in ("temperature_values","temperature_values_2"):
            return self.faces[view].camera(origin=(0,0,.47))
        if view == "overview":
            return ([1.55, -1.70, 1.48], [0, .02, .82])
        if view == "heater":
            return self.faces["heater"].camera(origin=(0, 0, .47))
        if view == "thermocouple_array":
            return self.faces["thermocouple_array"].camera(origin=(0, 0, .47))
        if view == "power_meter":
            return self.faces["power_meter"].camera(origin=(0, 0, .47))
        if view == "instruments":
            return ([.15, -1.42, 1.05], [.05, .10, .68])
        raise ValueError(f"unknown thermal conductivity camera view: {view}")


__all__ = ["BENCH_ORIGIN", "ThermalConductivityBench"]

ThermalConductivityIdentificationBench = ThermalConductivityBench
