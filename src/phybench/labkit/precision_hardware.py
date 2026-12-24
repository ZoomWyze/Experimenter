"""Machined fittings for fixed laboratory equipment. No inference from sample state."""
from math import cos, pi, sin

from pxr import Usd, UsdGeom

from . import geometry as geo
from .usd import place


def collar(inner, outer, height):
    """Closed sleeve on the positive z-axis, with two machined chamfers."""
    bevel = min((outer-inner)*.24, height*.15)
    return geo.lathe([(inner,0), (outer-bevel,0), (outer,bevel),
                      (outer,height-bevel), (outer-bevel,height), (inner,height)],
                     segments=48, closed_profile=True)


def fluted_drum(radius, height, *, flutes=24):
    cap = geo.lathe([(0,0),(radius,0),(radius,height*.92),
                     (radius*.93,height),(0,height)], segments=48)
    ridge = geo.lathe([(0,.08*height),(.05*radius,.08*height),
                       (.05*radius,.88*height),(0,.88*height)],segments=8)
    return geo.merge(cap, *(place(ridge,radius*cos(2*pi*j/flutes),
                                  radius*sin(2*pi*j/flutes),0) for j in range(flutes)))


def vernier_ring(radius, width, *, divisions=72):
    """Alternating long and short engraved index marks, no numerical readout."""
    marks = []
    for j in range(divisions):
        a = j*2*pi/divisions
        length = width if j%6 == 0 else width*.53
        tick = geo.rounded_box((length,.0007,.00025),.0001,corner_segments=2)
        r = radius - length/2
        marks.append(place(tick,r*cos(a),r*sin(a),0,rotations=(("z",j*360/divisions),)))
    return geo.merge(*marks)


# Only fixed enclosures with known, unobstructed surfaces. Never decorate a
# solution, sample, movable part, moving camera target or diagnostic element.
_SERVICES = {
    "Photometer/Body": "reader", "MassSpec/Analyzer": "reader",
    "Load/Housing": "forced", "Console/Body": "forced",
    "Workstation/Body": "forced", "Fluxmeter/Body": "forced",
    "Supply/Body": "forced", "Cooling/Recirculator": "forced",
    "Laser/Body": "optics", "LightSource/Body": "optics",
    "Feed/Pump0": "drive", "Feed/Pump1": "drive", "Supply/Pump": "drive",
    "Vacuum/Pump": "drive", "Pump0": "drive", "Pump1": "drive",
    "Centrifuge/Body": "drive", "Adsorption/Body": "forced",
    "Furnace/Insulation": "thermal", "XRD/Shield": "thermal",
    "Heater/Body": "thermal", "Driver/Base": "drive",
}


def fit_enclosures(fixture, bench):
    """Fit service covers in world space, resolving each task's own bench datum."""
    cache = UsdGeom.BBoxCache(Usd.TimeCode.Default(), ["default", "render"])
    for path, family in _SERVICES.items():
        prim = bench.GetStage().GetPrimAtPath(str(bench.GetPath())+"/"+path)
        if not prim or not prim.IsA(UsdGeom.Mesh):
            continue
        bounds = cache.ComputeWorldBound(prim).ComputeAlignedRange()
        x,y,z = bounds.GetMidpoint()
        w,d,h = bounds.GetSize()
        if w < .08 or d < .07 or h < .065:
            continue
        name = "Cabinets/"+path
        if family in ("optics","thermal"):
            # Heat rejection slots in the top cover, clear of the optical axis.
            width = w*.45
            pitch = width/11
            rib = geo.rounded_box((.46*pitch,d*.62,.0016),.0006,corner_segments=3)
            fixture.mesh(name+"/TopGrille",geo.merge(*(
                place(rib,x+(j-5)*pitch,y,z+h/2+.0005) for j in range(11))),fixture.rubber)
            continue
        if path in {"Load/Housing", "Workstation/Body"}:
            # Both use the entire front plane for a live status display.
            # Provide lateral cooling on the free right-hand side instead.
            vent = geo.rounded_box((.0015,.52*d,.004),.0005,corner_segments=3)
            fixture.mesh(name+"/Exhaust",geo.merge(*(
                place(vent,x+w/2+.0006,y,z+t*h*.056) for t in range(-5,6))),
                fixture.rubber)
            continue
        front = y - d/2
        height = .60*h
        width = .81*w
        base = front-.002
        fixture.part(name+"/Panel",(x,front-.0009,z),(width,.0022,height),
                     fixture.alloy if family=="reader" else fixture.enamel,.001)
        if family == "reader":
            # Recessed chamber door, continuous hinge and a narrow finger lip.
            fixture.part(name+"/DoorSeal",(x-.11*w,base-.0008,z),
                         (.49*w,.002,height*.81),fixture.rubber,.0009)
            fixture.part(name+"/Door",(x-.11*w,base-.002,z),
                         (.47*w,.002,height*.74),fixture.resin,.0009)
            fixture.part(name+"/Latch",(x-.11*w,base-.004,z+.14*height),
                         (.19*w,.006,.009),fixture.enamel,.002)
        count = 9 if family=="forced" else 6
        pitch = height*.71/count
        length = (.17 if family=="reader" else .48)*w
        slot = geo.rounded_box((length,.0017,pitch*.45),.0007,corner_segments=3)
        offset = .26*w if family=="reader" else 0.
        fixture.mesh(name+"/Grille",geo.merge(*(place(slot,x+offset,base-.0007,
                     z+(j-.5*(count-1))*pitch) for j in range(count))),fixture.rubber)
        if family!="reader" and width>.12:
            fixture.screws(name+"/Fix",[(x+i*.41*width,base,z+j*.34*height)
                                        for i in (-1,1) for j in (-1,1)],front=True)
