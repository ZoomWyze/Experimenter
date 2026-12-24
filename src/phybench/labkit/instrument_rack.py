"""Static fixtures for the assembled bench, in metres, Z up and -Y facing the user."""
from collections import defaultdict

from pxr import Usd, UsdGeom

from . import geometry as geo
from .usd import MaterialLibrary, author_mesh, place


def _display_rows(stage, bench):
    """Only combine adjacent, vertical LCDs on the same mounting plane."""
    bounds = UsdGeom.BBoxCache(Usd.TimeCode.Default(), ["default", "render"])
    rows = defaultdict(list)
    for prim in Usd.PrimRange(bench):
        if prim.GetName() != "Display" or not prim.IsA(UsdGeom.Mesh):
            continue
        if UsdGeom.Imageable(prim).ComputeVisibility() == "invisible":
            continue
        box = bounds.ComputeWorldBound(prim).ComputeAlignedRange()
        if box.IsEmpty():
            continue
        w, d, h = box.GetSize()
        if w < .20 or d > .0001 or h < .09:
            continue
        x, y, z = box.GetMidpoint()
        rows[round(y, 5), round(z, 5)].append((x-w/2, x+w/2, h))
    for (y, z), spans in sorted(rows.items()):
        group = []
        for span in sorted(spans):
            if group and not .023 <= span[0]-group[-1][1] <= .26:
                if len(group) > 1:
                    yield y, z, group
                group = []
            group.append(span)
        if len(group) > 1:
            yield y, z, group


class _Fixtures:
    def __init__(self, stage, path):
        self.stage, self.path = stage, path
        UsdGeom.Xform.Define(stage, path)
        m = MaterialLibrary(stage, path+"/Looks", str, quality="realtime")
        self.resin = m.preview("Resin", (.53,.562,.565), roughness=.49)
        self.enamel = m.preview("Enamel", (.114,.153,.17), metallic=.26, roughness=.36)
        self.trim = m.preview("Anodised", (.038,.181,.197), metallic=.3, roughness=.34)
        self.alloy = m.preview("SatinSteel", (.53,.60,.63), metallic=.74, roughness=.32)
        self.rubber = m.preview("Seal", (.023,.040,.056), roughness=.58)

    def mesh(self, name, shape, material):
        author_mesh(self.stage, self.path+"/"+name, shape, material)

    def part(self, name, center, size, material, radius=.003):
        self.mesh(name, place(geo.rounded_box(size, radius, corner_segments=3), *center), material)

    def screws(self, name, positions, *, front=False):
        turns = (("x",90),) if front else ()
        for kind, r, base, top, segments, mat in (
                ("Washer",.0065,0,.0012,20,self.alloy),
                ("Socket",.0024,.0012,.00132,6,self.rubber)):
            screw = geo.lathe([(0,base),(r,base),(r,top-.00005),(.92*r,top),(0,top)],
                              segments=segments)
            self.mesh(name+kind, geo.merge(*(place(screw,*p,rotations=turns)
                                            for p in positions)), mat)

    def console(self, name, y, z, spans):
        # The existing display seals stand proud of this continuous faceplate.
        # Its rear flange overlaps the independent module cases, below any jacks.
        l, r = spans[0][0]-.023, spans[-1][1]+.023
        c, w = (l+r)/2, r-l
        h = max(span[2] for span in spans)+.043
        face = y+.0016
        self.part(name+"/Fascia", (c,face+.014,z), (w,.028,h), self.enamel,.007)
        self.part(name+"/Apron", (c,face-.0006,z-h/2+.009), (w-.05,.0014,.003),
                  self.trim,.0006)
        for j, x in enumerate((l+.005,r-.005)):
            self.part(name+f"/Cheek{j}", (x,face+.021,z), (.010,.044,h+.002),
                      self.alloy,.0035)
        self.screws(name+"/Corner", [(x,face,z+dz) for x in (l+.015,r-.015)
                                     for dz in (-h/2+.012,h/2-.012)], front=True)
        # Recessed rails on each removable module. Use the gap between
        # neighbouring faces, never the area occupied by the reading texture.
        for j,(a,b,height) in enumerate(spans):
            for s,side in enumerate((-1,1)):
                self.part(name+f"/Key{j}_{s}",((a+b)/2,face-.0009,
                          z+side*(height/2+.010)),(b-a+.012,.002,.005),
                          self.alloy if side>0 else self.rubber,.00085)
        slots = []
        for a,b in zip(spans,spans[1:]):
            mid = (a[1]+b[0])/2
            # Louvered inserts sit between readouts, clear of the optical faces.
            width = min(.044,(b[0]-a[1])*.47)
            slot = geo.rounded_box((width,.0014,.003), .0006, corner_segments=2)
            slots.extend(place(slot,mid,face-.00045,z+.007*i) for i in range(-4,5))
        if slots:
            self.mesh(name+"/Louvers",geo.merge(*slots),self.rubber)

    def deck(self, points):
        # Replace the generic 4.2 m slab with a fitted instrument carrier.
        # The original 510 mm equipment datum and all foot locations are fixed.
        l,f = points.min(axis=0)[:2]-.033
        r,b = points.max(axis=0)[:2]+.033
        x,y,w,d = (r+l)/2,(b+f)/2,r-l,b-f
        self.part("Carrier/Isolator",(x,y,.474),(w-.024,d-.024,.008),self.rubber)
        self.part("Carrier/Skirt",(x,y,.485),(w-.004,d-.004,.014),self.enamel,.004)
        self.part("Carrier/Edge",(x,f+.0018,.485),(w-.055,.001,.0035),self.trim)
        self.part("Carrier/Surface",(x,y,.501),(w,d,.018),self.resin,.0055)
        self.part("Carrier/RearLip",(x,b-.010,.517),(w-.068,.007,.014),self.alloy)
        self.screws("Carrier/Fixing",[(u,v,.51) for u in (l+.017,r-.017)
                                       for v in (f+.017,b-.017)])

    def wet_station(self, *, calibration):
        # Capture the stirrer, electrode post and pH meter on a common sled.
        self.part("Sled/Front",(.133,-.094,.517),(.469,.008,.014),self.trim)
        for j,x in enumerate((-.097,.363)):
            self.part(f"Sled/Side{j}",(x,.022,.517),(.008,.228,.014),self.alloy)
        if calibration:
            return
        self.part("Sled/Bridge",(0,.137,.516),(.144,.014,.012),self.enamel)
        self.screws("Sled/Anchor",[(x,y,.523) for x in (-.08,.08) for y in (.16,.282)])

    def optical_rail(self, x, y, z, length):
        self.part("Track/Slot",(x,y-.00035,z),(length-.012,.0008,.007),self.rubber)
        self.part("Track/Edge",(x,y-.00045,z+.007),(length-.012,.001,.002),self.alloy)
        for j,s in enumerate((-1,1)):
            u = x+s*(length/2-.021)
            self.part(f"Track/End{j}",(u,y-.002,z),(.032,.004,.025),self.enamel)
            self.screws(f"Track/Lock{j}",[(u,y-.004,z)],front=True)


def assemble_station(stage, root_path, points):
    """Install passive mechanical hardware once, before simulation starts."""
    bench = stage.GetPrimAtPath(root_path+"/Bench")
    path = root_path+"/Station"
    if not bench or stage.GetPrimAtPath(path):
        return
    top = stage.GetPrimAtPath(root_path+"/Bench/Environment/BenchTop")
    rows = list(_display_rows(stage, bench))
    task = root_path.rsplit("/",1)[-1]
    rails = {"double_slit_geometry_identification","photoelectric_effect_identification",
             "thermal_conductivity_identification"}
    from .reagent_racks import install_holders
    from .precision_hardware import fit_enclosures
    fixture = _Fixtures(stage,path)
    fit_enclosures(fixture, bench)
    if top:
        fixture.deck(points)
        UsdGeom.Imageable(top).MakeInvisible()
    install_holders(fixture, task)
    for i,row in enumerate(rows):
        fixture.console(f"Console{i}",*row)
    if task in {"titration","buffer_prep","ph_meter_fault"}:
        fixture.wet_station(calibration=task=="ph_meter_fault")
    if task == "double_slit_geometry_identification":
        fixture.optical_rail(.275,-.020,.56,2.)
    elif task in rails:
        fixture.optical_rail(0,-.020,.56,1.45)
    elif task == "michelson_refractivity_identification":
        fixture.optical_rail(0,-.05,.545,1.25)
