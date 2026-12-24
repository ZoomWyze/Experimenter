"""Shared furniture and public instrument artwork for research pilot benches."""
from pathlib import Path
import tempfile
from PIL import Image, ImageDraw
from phybench.labkit import geometry as geo
from phybench.labkit.usd import place
from phybench.labkit.instrument_face import InstrumentFace
from phybench.labkit.textures import font
from phybench.tasks.circuit.assets import CircuitBench


def reading_panel(title, rows, caption='', conditions=''):
    """One immutable event. Values/identities come only from displayed readings."""
    image = Image.new('RGB', (1024, 512), (232, 239, 222))
    draw = ImageDraw.Draw(image)
    draw.text((24, 12), title, font=font(32, bold=True), fill=(20, 36, 25))
    draw.text((24, 55), caption, font=font(25), fill=(20, 36, 25))
    draw.text((24, 90), conditions, font=font(24), fill=(20, 36, 25))
    for i, row in enumerate(rows):
        y = 145 + 37*i
        value = f"{row['value']:.4f}".rstrip('0').rstrip('.') if row['value'] else '0'
        draw.text((24, y), f"#{row['reading_id']}  {row['instrument']}", font=font(29), fill=(14, 26, 18))
        draw.text((555, y), f"{value} {row['unit']}", font=font(29), fill=(14, 26, 18))
    if not rows:
        draw.text((280, 250), 'NO ACQUISITION', font=font(38), fill=(14, 26, 18))
    return image


class ResearchBench(CircuitBench):
    """No task identities, science, hidden parameters or experiment geometry."""
    def __init__(self, *args, texture_dir=None, texture_resolver=None, **kwargs):
        super().__init__(*args, texture_dir=texture_dir, texture_resolver=texture_resolver, **kwargs)
        self.instrument_texture_dir = Path(texture_dir) if texture_dir else Path(tempfile.gettempdir())/'phybench-research-faces'
        self.instrument_texture_resolver = texture_resolver or str

    def box(self, name, center, size, material):
        return self._mesh(name, place(geo.rounded_box(size, min(size)/10), *center), material)

    def cylinder(self, name, center, radius, height, material):
        return self._mesh(name, place(geo.lathe([(0,0),(radius,0),(radius,height),(0,height)], segments=48), *center), material)

    def foundation(self, title, plot_title):
        self.m = self._materials()
        self.build_environment()
        self.case = self.materials.plastic_shell('ResearchCase', (.10,.17,.23), roughness=.5)
        self.metal = self.materials.brushed_metal('ResearchSteel', (.6,.64,.68), metallic=.7, roughness=.35)
        self.ceramic = self.materials.preview('ResearchCeramic', (.86,.88,.82), roughness=.6)
        self.red = self.materials.preview('ResearchRed', (.55,.08,.04), roughness=.5)
        self.blue = self.materials.preview('ResearchBlue', (.05,.18,.55), roughness=.5)
        self.faces = {}
        for key,x,label in [('meter',-.29,title),('plot',.29,plot_title)]:
            self.box(key+'/Case',(x,.22,.47),(.54,.09,.29),self.case)
            self.box(key+'/Stand',(x,.25,.1945),(.04,.04,.261),self.metal)
            self.box(key+'/Foot',(x,.22,.052),(.25,.20,.024),self.case)
            self.faces[key] = InstrumentFace(self,key,(x,.173,.47),.52,label,emissive=True)
        self.build_lights()

    def show_readings(self, state, title, conditions=''):
        rows = state.get('readings', [])
        event = state.get('events', [])
        caption = event[-1]['event_id'] if event else 'Ready'
        self.faces['meter'].set_image(reading_panel(title, rows, caption, conditions))

    def camera_view(self, view):
        if view in self.faces:
            return self.faces[view].camera()
        if view in ('overview','instruments'):
            return ([1.05,-1.65,1.35],[0.,.02,.72])
        if view == 'apparatus':
            return ([.7,-1.,1.12],[0.,-.18,.60])
        raise ValueError('unknown instrument view')
