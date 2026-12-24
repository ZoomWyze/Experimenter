"""Fixed labware retainers. Dimensions are in mm in the equipment frame.

Each row gives the support elevation and the (x, y, outside radius) of each
vessel. Raised shelves also specify their worktop elevation. The collars
surround the glass, leaving the actual glass floor on its existing support.
"""
from . import geometry as geo
from .usd import place


def row(x, y, pitch, count, radius):
    return [(x+i*pitch,y,radius) for i in range(count)]


_STOCK = (510, [(-480,310,37),(-360,310,43),(-225,325,33)])
_INDICATORS = (510,row(-250,137,50,3,16))
RACKS = {
    "titration": [(555,_STOCK[1],510),_INDICATORS],
    "buffer_prep": [(555,_STOCK[1],510),_INDICATORS],
    "conductometric_kinetics": [_STOCK],
    "ph_meter_fault": [(764,row(-440,300,105,8,28)+[(427,300,37)],510)],
    "calorimetry": [(510,[(-200,-10,26),(-80,-10,26)])],
    "protein_working_solution_prep": [(725,row(315,250,93,3,32)+[(594,250,25)],495),
                                      (495,[(470,-140,22)])],
    "batch_distillation_prep": [(514,row(-50,280,85,8,22)), (515,[(750,240,40)]),
                               (515,[(143,20,25)])],
    "spectral_mixture_prep": [(732,row(-480,290,200,5,27),510),(510,[(370,80,27)])],
    "acid_base_liquid_liquid_extraction": [(520,[(-280,-160,24),(280,-160,24)])],
    "recrystallization_prep": [(495,row(-510,310,100,2,30)),(495,[(20,240,35),(170,220,41)])],
    "solid_state_spinel_preparation": [(510,row(-480,-220,120,2,42))],
    "enzyme_fractionation_prep": [(550,row(-270,-320,56,6,14))],
    "coupled_assay_diagnosis": [(510,row(-530,-350,160,4,26))],
    "enzyme_inhibition_identification": [(510,row(-180,-50,140,4,26))],
    "competitive_adsorption_identification": [(510,row(-500,-170,200,2,45)),(510,[(560,-200,50)])],
    "membrane_transport_identification": [(543,[(-500,-320,47)]),(510,[(510,-130,55)])],
    "isopentyl_acetate_prep": [(510,[(-80,-140,35)]),(540,[(180,-120,32)])],
    "fruit_amino_acid_diagnosis": [(540,row(-280,-230,80,8,12)),(540,row(-80,100,100,3,17))],
}


def install_holders(fixture, task):
    if task in {"titration","buffer_prep"}:
        from pxr import UsdGeom, Gf
        path = fixture.path.rsplit("/",1)[0]+"/Bench/Reagents/"
        for bottle in ("NaOH","Unknown","WashBottle"):
            group = UsdGeom.Xform.Define(fixture.stage,path+bottle)
            group.AddTranslateOp(opSuffix="riser").Set(Gf.Vec3d(0,0,.045))
    for index, spec in enumerate(RACKS.get(task,())):
        z = spec[0]/1000
        positions = [(x/1000,y/1000,r/1000) for x,y,r in spec[1]]
        name = f"Labware/Bank{index}"
        left = min(x-r for x,y,r in positions)-.013
        right = max(x+r for x,y,r in positions)+.013
        back = max(y+r for x,y,r in positions)+.012
        front = min(y-r for x,y,r in positions)-.012
        if task=="spectral_mixture_prep" and index==0:
            left,right,front = -.57,.41,.236
        if task=="protein_working_solution_prep" and index==0:
            left,right,front=.268,.640,.205
        if len(spec)==3:
            # Load-bearing shelf under the elevated bottles and nameplates.
            base = spec[2]/1000
            h = z-base-.016
            fixture.part(name+"/Shelf",((left+right)/2,(back+front)/2,z-.008),
                         (right-left,back-front,.016),fixture.resin)
            fixture.part(name+"/Fascia",((left+right)/2,front,z-.008),
                         (right-left-.012,.002,.009),fixture.trim)
            for j,u in enumerate((left+.034,(left+right)/2,right-.034)):
                fixture.part(name+f"/Post{j}",(u,(front+back)/2,base+h/2),
                             (.019,back-front-.014,h),fixture.alloy)
        # Brushed steel rim with end returns on raised stock shelves.
        # Never add a rail in front of a scale or floating above the support.
        if len(spec)==3:
            for j,px in enumerate((left+.004,right-.004)):
                fixture.part(name+f"/EndPlate{j}",(px,(front+back)/2,z-.006),
                             (.007,back-front,.020),fixture.enamel,.002)
            fixture.part(name+"/RearGuard",((left+right)/2,back-.004,z+.018),
                         (right-left-.012,.005,.036),fixture.alloy,.002)
        seats=[]
        for x,y,r in positions:
            # A 1.5 mm radial gap, rolled upper lip and flared outer flange.
            t=min(.012,r*.40)
            profile=[(r+.0015,0),(r+.0015,t-.0007),(r+.0022,t),(r+.004,t),
                     (r+.0048,t-.001),(r+.0048,.002),(r+.006,.0015),(r+.006,0)]
            seats.append(place(geo.lathe(profile,segments=40,closed_profile=True),x,y,z))
        fixture.mesh(name+"/Sockets",geo.merge(*seats),fixture.trim)
        if len(positions)==1:
            continue
        # Low rear rail linked to the individual collars. Keep the front open
        # so that the lowest printed graduations and all labels stay exposed.
        fixture.part(name+"/Spine",((left+right)/2,back-.003,z+.006),
                     (right-left,.006,.012),fixture.enamel,.0017)
        for j,(x,y,r) in enumerate(positions):
            end = y+r+.004
            if end<back-.005:
                fixture.part(name+f"/Web{j}",(x,(back-.005+end)/2,z+.002),
                             (.009,back-.005-end,.004),fixture.alloy,.001)
        for j,x in enumerate((left+.003,right-.003)):
            fixture.part(name+f"/Stop{j}",(x,(back+front)/2,z+.005),
                         (.006,back-front,.010),fixture.alloy,.002)
