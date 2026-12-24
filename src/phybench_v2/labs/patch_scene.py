"""USD test sockets, insulated wires and pivoted controls in bench coordinates."""
from .shared_scene import get_shared_scene
from .wiring import sockets, route


def compose(stage, lab, panel, before=None, after=None, *, animate=False):
    from pxr import UsdGeom, Gf, Usd
    root = "/World/Patch"
    stations = {s.instrument_id: s for s in get_shared_scene(lab).stations}
    pins = sockets(lab)
    red, black, brass = (.84, .045, .018), (.025, .04, .08), (.95, .60, .12)
    if animate:
        stage.SetTimeCodesPerSecond(24)
        stage.SetStartTimeCode(0)
        stage.SetEndTimeCode(24)

    def shape(path, pos, size, color, cylinder=False):
        if cylinder:
            obj = UsdGeom.Cylinder.Define(stage, path)
            obj.CreateAxisAttr("Y")
            obj.CreateHeightAttr(size[1])
            obj.CreateRadiusAttr(size[0])
        else:
            obj = UsdGeom.Cube.Define(stage, path)
            obj.CreateSizeAttr(1.)
        obj.AddTranslateOp().Set(Gf.Vec3d(*pos))
        if not cylinder:
            obj.AddScaleOp().Set(Gf.Vec3f(*size))
        obj.CreateDisplayColorAttr([color])

    plated = set()
    for i, (pin, xyz) in enumerate(pins.items()):
        x, y, z = xyz
        station = pin.rsplit(".", 1)[0]
        if station not in plated:
            placement = stations[station]
            center_x = placement.x_m + placement.width_m * .29
            center_y = placement.y_m - placement.depth_m / 2 - .018
            shape(f"{root}/PortPlate_{station}", (center_x, center_y, .047),
                  (.044, .010, .003), (.12, .15, .18))
            plated.add(station)
        shape(f"{root}/Jack{i}", (x, y, z), (.0025, .004),
              red if pin.endswith("+") else black, True)
    for i, (a, b) in enumerate(panel.get("leads", [])):
        curve = UsdGeom.BasisCurves.Define(stage, f"{root}/Wire{i}")
        pts = route(pins[a], pins[b])
        curve.CreateTypeAttr("linear")
        curve.CreateCurveVertexCountsAttr([len(pts)])
        curve.CreatePointsAttr(pts)
        curve.CreateWidthsAttr([.0035])
        curve.SetWidthsInterpolation("constant")
        color = red if a.endswith("+") and b.endswith("+") else (
            black if a.endswith("-") and b.endswith("-") else (.07, .42, .78))
        curve.CreateDisplayColorAttr([color])
        for j, (x, y, z) in enumerate((pts[0], pts[-1])):
            shape(f"{root}/Plug{i}_{j}", (x, y-.004, z), (.002, .006), color, True)

    if not after:
        return
    for name in ("knife_switch", "rheostat_box"):
        if name not in stations:
            continue
        st = stations[name]
        pivot = root + "/" + name
        mount = UsdGeom.Xform.Define(stage, pivot)
        mount.AddTranslateOp().Set((st.x_m, st.y_m-st.depth_m/2-.025, .105))
        shape(pivot+"/Axle", (0, 0, 0), (.026, .046), brass, True)
        rotor = UsdGeom.Xform.Define(stage, pivot+"/Rotor")
        op = rotor.AddRotateYOp()
        if name == "knife_switch":
            shape(pivot+"/Rotor/Arm", (0, -.024, .034), (.016, .014, .078), brass)
            shape(pivot+"/Rotor/Grip", (0, -.024, .074), (.027, .026, .032), red)
            def angle(s):
                return 47. if s["energized"] else -47.
        else:
            shape(pivot+"/Rotor/Dial", (0, -.024, 0), (.045, .024), black, True)
            shape(pivot+"/Rotor/Index", (0, -.038, .024), (.008, .004, .036), brass)
            def angle(s):
                import math
                return -140.+280.*math.log10(s["load_ohm"])/3.
        op.Set(angle(after))
        if animate:
            for t in range(25):
                f = t/24
                eased = f*f*(3-2*f)
                op.Set(angle(before)*(1-eased)+angle(after)*eased, Usd.TimeCode(t))
