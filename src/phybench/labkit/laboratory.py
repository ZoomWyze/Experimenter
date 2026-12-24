"""Laboratory furniture and fittings in metres, shared by Studio and USD export."""
from pxr import UsdGeom

from . import geometry as geo
from .usd import MaterialLibrary, author_mesh, place


def build_workbench(stage):
    """Keep the original equipment datum. The finished floor is 865 mm below it."""
    root = "/World/Room"
    UsdGeom.Xform.Define(stage, root)
    m = MaterialLibrary(stage, root + "/Looks", str, quality="realtime")
    edge = m.rubber_foot("Edge", (.027, .042, .049))
    stone = m.preview("Resin", (.76, .80, .81), roughness=.46, clearcoat=.09)
    frame = m.preview("PowderCoat", (.39, .47, .51), metallic=.22, roughness=.43)
    enamel = m.preview("Enamel", (.58, .65, .65), roughness=.36, clearcoat=.18)
    alloy = m.brushed_metal("Handles", (.49, .55, .57))
    teal = m.preview("Trim", (.022, .23, .26), roughness=.42)
    wall = m.preview("Wall", (.79, .83, .85), roughness=.85)
    floor = m.preview("Floor", (.56, .62, .65), roughness=.74)

    def part(name, center, size, material, bevel=.003):
        data = geo.rounded_box(size, bevel, corner_segments=2)
        author_mesh(stage, root + "/" + name, place(data, *center), material)

    part("Floor", (0, 0, -.455), (8, 8, .12), floor)
    part("BackWall", (0, 2.60, 1.95), (8, .10, 4.70), wall)
    part("SideWall", (-3, .1, 1.95), (.10, 5.2, 4.70), wall)
    part("Table", (0, .26, .45), (4.36, 1.62, .04), stone, .006)
    part("TableEdge", (0, .26, .425), (4.35, 1.61, .01), edge)
    for i, y in enumerate((-.435, .955)):
        part(f"Frame/Rail{i}", (0, y, .38), (4.20, .07, .08), frame)
        for j, x in enumerate((-2.06, -.97, .97, 2.06)):
            prefix = f"Frame/Leg{i}_{j}"
            part(prefix, (x, y, .001), (.07, .07, .678), frame)
            part(prefix + "Ferrule", (x, y, -.348), (.072, .072, .020), edge)
            for name, r, z, h, mat in (("Adjuster", .015, -.38, .022, alloy),
                                        ("Pad", .042, -.395, .015, edge)):
                shape = geo.lathe([(0, 0), (r, 0), (r, h-.002), (r-.002, h), (0, h)], segments=24)
                author_mesh(stage, root + "/" + prefix + name, place(shape, x, y, z), mat)
    for j, x in enumerate((-2.06, -.97, .97, 2.06)):
        part(f"Frame/Brace{j}", (x, .26, .38), (.07, 1.32, .08), frame)
    # Rear trunking has a raised lip and end brackets tied into the frame.
    part("Tray/Base", (0, .815, .24), (4.05, .16, .012), frame)
    part("Tray/Lip", (0, .74, .273), (4.05, .01, .054), frame)
    for i, x in enumerate((-1.95, 0, 1.95)):
        part(f"Tray/Bracket{i}", (x, .91, .32), (.04, .03, .17), frame)
    # Cable service strip at the rear, clear of the working surface.
    part("Services/Plinth", (0,.84,.525), (4.12,.105,.11), frame)
    part("Services/Cap", (0,.84,.584), (4.13,.112,.008), alloy)
    part("Services/Trim", (0,.786,.561), (4.08,.003,.006), teal, .001)
    for i,x in enumerate((-1.70, -.94, .94, 1.70)):
        part(f"Services/Insert{i}", (x,.784,.519), (.264,.008,.066), edge)
        for j,dx in enumerate((-.08,0,.08)):
            part(f"Services/Plate{i}_{j}", (x+dx,.777,.519), (.069,.006,.057), enamel)
            for k,s in enumerate((-.010,.010)):
                part(f"Services/Socket{i}_{j}_{k}", (x+dx+s,.773,.519), (.004,.002,.014), edge, .0008)
    for side, x in enumerate((-1.515, 1.515)):
        key = f"Storage/Bank{side}"
        part(key, (x, -.07, .0275), (.96, .72, .625), edge)
        part(key + "Trim", (x, -.444, .312), (.944, .03, .014), teal)
        for j, (z, height) in enumerate(((.235, .13), (.091, .15), (-.135, .294))):
            part(key + f"Drawer{j}", (x, -.445, z), (.944, .03, height), enamel)
            grip = z + height / 2 - .04
            for k, dx in enumerate((-.14, .14)):
                part(key + f"Lug{j}_{k}", (x+dx, -.474, grip), (.017, .028, .016), alloy)
            part(key + f"Handle{j}", (x, -.495, grip), (.307, .016, .016), alloy, .006)


def face_trim(bench, name, center, width):
    """Two-step machined surround behind the LCD. Never cover a display pixel."""
    x, y, z = center
    if width < .1 or "label" in name.lower():
        # Rigid label holders follow their flask or instrument. Keep the
        # printed surface a fraction of a millimetre clear of the backing.
        depth = .005 if width < .18 else .008
        shape = geo.rounded_box((width+.003, depth, width/2+.003), .001)
        mat = bench.materials.preview("LabelHolder", (.16,.24,.26), roughness=.47)
        bench._mesh(name + "/Backing", place(shape, x,y+.00025+depth/2,z), mat)
        return
    rim = min(.005, width * .022)
    m = bench.materials
    for part, extra, front, depth, mat in (
        ("Seal", rim * .52, .00025, .001, m.rubber_foot("LCDSeal")),
        ("Chassis", rim, .00125, min(.024, width * .082),
         m.preview("LCDFrame", (.075, .112, .134), metallic=.48, roughness=.32)),
    ):
        size = (width + 2*extra, depth, width/2 + 2*extra)
        shape = geo.rounded_box(size, min(depth*.45, extra), corner_segments=3)
        bench._mesh(name + "/" + part, place(shape, x, y+front+depth/2, z), mat)


def mount_feet(bench, name, x, y, span_x, span_y, lower, upper):
    """Four flanged vibration pads. Spans are the centre distances, not extents."""
    height = upper - lower
    radius = min(.014, span_y*.26, span_x*.16)
    shape = geo.lathe([(0, 0), (radius, 0), (radius, height*.72),
                       (radius*.82, height*.88), (radius*.82, height), (0, height)], segments=20)
    pads = [place(shape, x+i*span_x, y+j*span_y, lower)
            for i in (-.5, .5) for j in (-.5, .5)]
    bench._mesh(name + "/Pads", geo.merge(*pads), bench.materials.rubber_foot("Isolators"))


def instrument_base(bench, width, depth, height, *, center_y=0., center_x=0.):
    """Anodised edge channels and captive fasteners outside the usable field."""
    alloy = bench.materials.brushed_metal("SatinTrim", (.46,.51,.53), roughness=.31)
    seal = bench.materials.rubber_foot("ChannelSeal")
    for side, sign in enumerate((-1, 1)):
        for name, dz, h, mat in (("Trim", .47, .11, alloy), ("Seal", .33, .045, seal)):
            piece = geo.rounded_box((width-.042,.002,height*h),.0007,corner_segments=2)
            bench._mesh(f"Edging/{name}{side}",
                        place(piece,center_x,center_y+sign*(depth/2+.0007),height*dz),mat)
    positions = [(center_x+sx*(width/2-.023), center_y+sy*(depth/2-.024), height)
                 for sx in (-1, 1) for sy in (-1, 1)]
    rim = geo.lathe([(.003,0),(.008,0),(.007,.0016),(.003,.0016)],
                    closed_profile=True,segments=20)
    bolt = geo.lathe([(0,0),(.003,0),(.003,.001),(0,.001)],segments=6)
    for label, part, mat in (("Rims",rim,alloy),("Bolts",bolt,seal)):
        bench._mesh("Edging/"+label,geo.merge(*(place(part,*p) for p in positions)),mat)


def signal_lead(bench, name, points, radius=.003, color=(.026,.052,.065)):
    """Fixed signal harness with a compression gland on each chassis."""
    from .electrical import rounded_route
    import numpy as np

    mat = bench.materials.preview("Jacket"+name, color, roughness=.64)
    metal = bench.materials.brushed_metal("CableGland")
    prefix = "Harness/" + name
    path = rounded_route(points, bend=radius*9)
    bench._mesh(prefix,geo.tube(path,radius,segments=12),mat)
    for i,line in enumerate((path,path[::-1])):
        start = line[0]
        delta = line[1] - start
        tip = start + delta * min(.8, radius*4/np.linalg.norm(delta))
        bench._mesh(prefix+f"Gland{i}",geo.tube([start,tip],radius*2.1,segments=16),metal)
