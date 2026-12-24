"""Photometer and measured glassware on the existing chemistry workbench.

All geometry is in metres. Photometric values come only from display records.
"""
from __future__ import annotations
import math
from pxr import UsdGeom
from phybench.labkit import geometry as geo
from phybench.labkit.usd import place,update_mesh
from phybench.labkit.instrument_face import InstrumentFace
from phybench.tasks.titration.assets import TitrationBench
# The volumetric flask profile is shared with the archived standard-solution bench.
PROFILE = ((0., .027), (.065, .035), (.095, .008), (.22, .008))


def volume_at(height):
    volume = 0.
    for (z0, r0), (z1, r1) in zip(PROFILE, PROFILE[1:]):
        dz = min(max(height - z0, 0.), z1 - z0)
        radius = r0 + (r1 - r0) * dz / (z1 - z0)
        volume += math.pi * dz * (r0 * r0 + r0 * radius + radius * radius) / 3
    return volume * 1e6


def flask_height(volume_ml):
    low, high = 0., PROFILE[-1][0]
    for _ in range(45):
        mid = (low + high) / 2
        if volume_at(mid) < volume_ml:
            low = mid
        else:
            high = mid
    return (low + high) / 2

SCALE=(100/250)**(1/3)
FLASK_CENTER=(.37,.08,.042)


def flask_mesh(volume):
    height=flask_height(max(.001,volume)/SCALE**3)
    points=[(r*SCALE,z*SCALE) for z,r in PROFILE if z<height]
    radius=PROFILE[-1][1]
    for (z0,r0),(z1,r1) in zip(PROFILE,PROFILE[1:]):
        if z0<=height<=z1:
            radius=r0+(r1-r0)*(height-z0)/(z1-z0)
            break
    return place(geo.lathe([(0,0),*points,(radius*SCALE,height*SCALE),(0,height*SCALE)]),*FLASK_CENTER)


def instrument_lines(state):
    rows={r['instrument']:r for r in state.get('instrument_records',[])}
    def value(name,digits):
        return f"{rows[name]['value']:.{digits}f}" if name in rows else '----'
    absorbance=rows.get('absorbance',{})
    return {
        'photometer':[f"{value('absorbance',3)} AU {absorbance.get('range_status','')}".rstrip(),f"{absorbance.get('wavelength_nm','---')} nm",
                      f"Sample {absorbance.get('sample_id','--')}"],
        'dispenser':[f"Aliquot #{rows.get('aliquot_ml',{}).get('sample_id','--')}: {value('aliquot_ml',2)} mL",
                     f"Vial #{rows.get('sample_volume_ml',{}).get('sample_id','--')}: {value('sample_volume_ml',2)} mL",
                     f"Transfer {value('transfer_ml',2)} mL"],
        'flask':[f"{value('batch_volume_ml',2)} mL",'Mixed' if state.get('mixed') else 'Not mixed']}


class SpectralMixturePrepBench(TitrationBench):
    def build(self):
        self.m=self._m()
        self.build_environment()
        UsdGeom.Imageable(self.stage.GetPrimAtPath(self.bench_path+'/Environment/LabRecord')).GetVisibilityAttr().Set('invisible')
        case=self.materials.preview('PhotometerCase',(.13,.18,.23),roughness=.4)
        light=self.materials.preview('PhotometerPanel',(.75,.79,.82),roughness=.45)
        self._mesh('Photometer/Case',place(geo.rounded_box((.34,.22,.20),.012),-.285,.05,.14),case)
        self._mesh('Photometer/SampleLid',place(geo.rounded_box((.10,.10,.012),.004),-.175,.07,.246),light)
        self.photometer=InstrumentFace(self,'Photometer',(-.285,-.061,.15),.29,'ABSORBANCE',[],emissive=True)
        # Spare 10 mm optical path cuvette, supported by its holder.
        self._mesh('Cuvette/Holder',place(geo.rounded_box((.05,.05,.012),.003),-.48,-.04,.046),case)
        for x,y,w,d in [(-.486,-.04,.001,.014),(-.474,-.04,.001,.014),(-.48,-.046,.012,.001),(-.48,-.034,.012,.001)]:
            self._mesh('Cuvette/Wall'+str(abs(int(x*1000)))+str(abs(int(y*1000))),
                       place(geo.rounded_box((w,d,.04),.0002),x,y,.072),self.m['glass'])
        self._mesh('Cuvette/Base',place(geo.rounded_box((.014,.014,.002),.0002),-.48,-.04,.053),self.m['glass'])
        self._mesh('Dispenser/Case',place(geo.rounded_box((.29,.12,.18),.008),.12,-.16,.13),case)
        self.dispenser=InstrumentFace(self,'Dispenser',(.12,-.221,.14),.27,'VOLUME METER',[],emissive=True)
        self._mesh('Dispenser/Outlet',geo.tube([(.20,-.16,.22),(.20,-.16,.29),(.28,-.16,.29),(.28,-.16,.25)],.003,segments=16),self.m['stainless'])
        self._mesh('Dispenser/VialHolder',place(geo.rounded_box((.045,.045,.008),.003),.28,-.16,.044),case)
        self._mesh('Dispenser/ReceivingVial',place(geo.lathe([
            (0,0),(.013,0),(.013,.065),(.0115,.065),(.0115,.002),(0,.002)
        ],segments=48),.28,-.16,.048),self.m['glass'])
        # Scaled calibrated profile preserves the 100 mL geometric mark.
        outer=[((r+.0015)*SCALE,z*SCALE) for z,r in PROFILE]
        inner=[(r*SCALE,z*SCALE) for z,r in reversed(PROFILE)]
        self._mesh('Flask/Glass',place(geo.lathe([(0,-.002),*outer,*inner,(0,0)]),*FLASK_CENTER),self.m['glass'])
        self._mesh('Flask/Rim',place(geo.lathe([(.008*SCALE,.218*SCALE),(.010*SCALE,.218*SCALE),
            (.010*SCALE,.222*SCALE),(.008*SCALE,.222*SCALE)],segments=48,closed_profile=True),*FLASK_CENTER),self.m['glass'])
        self.flask_liquid=self._mesh('Flask/Liquid',flask_mesh(0.),
            self.materials.liquid('Mixture',(.25,.65,.7),opacity=.3))
        mark=flask_height(250)*SCALE
        mark_radius=PROFILE[-1][1]
        for (z0,r0),(z1,r1) in zip(PROFILE,PROFILE[1:]):
            if z0<=mark/SCALE<=z1:
                mark_radius=r0+(r1-r0)*(mark/SCALE-z0)/(z1-z0)
                break
        mark_radius=(mark_radius+.0016)*SCALE
        self._mesh('Flask/Mark100mL',place(geo.lathe([(mark_radius,mark-.0005),(mark_radius,mark+.0005)],segments=64),*FLASK_CENTER),case)
        self._mesh('Flask/ReadoutHousing',place(geo.rounded_box((.20,.018,.11),.004),.61,-.08,.095),case)
        self.flask=InstrumentFace(self,'FlaskReadout',(.61,-.090,.095),.19,'BATCH / 100 mL',[],emissive=True)
        # Five labelled source bottles; labels contain public nominal data only.
        for i,label in enumerate(('BLANK','STANDARD A','STANDARD B','STOCK A','STOCK B')):
            x=-.48+i*.20
            body=geo.lathe([(0,0),(.027,0),(.027,.105),(.013,.125),(.013,.145),(0,.145)])
            self._mesh(f'Sources/Bottle{i}',place(body,x,.29,.262),self.m['glass'])
            self._mesh(f'Sources/Cap{i}',place(geo.lathe([(0,0),(.015,0),(.015,.014),(0,.014)]),x,.29,.407),case)
            self._mesh(f'Sources/LabelStand{i}',place(geo.rounded_box((.15,.012,.07),.002),x,.245,.297),light)
            InstrumentFace(self,f'SourceLabel{i}',(x,.238,.297),.14,label,
                           ['0.500 mmol/L' if 'STANDARD' in label else 'Nominal 2.5 mM' if 'STOCK' in label else 'Solvent'])
        self.build_lights()
        self.set_state({})
        return self

    def set_state(self,state):
        lines=instrument_lines(state)
        self.photometer.set(lines['photometer'])
        self.dispenser.set(lines['dispenser'])
        self.flask.set(lines['flask'])
        volume=min(100.,max(0.,state.get('batch_volume_ml',0.)))
        update_mesh(self.flask_liquid,flask_mesh(volume))
        UsdGeom.Imageable(self.flask_liquid).GetVisibilityAttr().Set('inherited' if volume else 'invisible')

    def camera_view(self,view):
        if view=='spectrophotometer':
            return self.photometer.camera()
        if view=='dispenser':
            return self.dispenser.camera()
        if view=='flask':
            return self.flask.camera()
        return ([.14,-1.51,1.29],[.04,.06,.69])
