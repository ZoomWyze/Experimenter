"""Small physical instrument displays; textures contain only supplied public displays.

Images are authored on first use in the rendering runtime. Immutable content-addressed
files avoid stale RTX texture caches. This is a face on an instrument, not a replacement
for a scene observation or a synthetic screenshot.
"""
from __future__ import annotations

import hashlib
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw
from pxr import Gf, Sdf, UsdShade

from . import geometry as geo
from .textures import centered, font
from .usd import place
from .laboratory import face_trim


PAPER = (247, 251, 252)
INK = (13, 34, 52)
TEAL = (0, 84, 98)


def panel_font(draw, text, maximum, width, height):
    """Fit a complete public string, including any units and identifiers."""
    size = int(maximum)
    while size >= 10:
        face = font(size, bold=True)
        x0, y0, x1, y1 = draw.textbbox((0, 0), text, font=face)
        factor = min(width/max(1,x1-x0), height/max(1,y1-y0))
        if factor >= 1:
            return face
        size = min(size-1, int(size*factor))
    raise ValueError("Instrument text does not fit the panel")


def readout_plate(title, lines, *, precision=False):
    """Instrument-specific finishes with fixed layout across all measurements."""
    name = title.upper()
    if any(word in name for word in ("PRESSURE", "DIFFERENTIAL", "VOLT", "CURRENT",
                                      "TRANSPORT", "RESISTANCE", "POWER", "TENSION")):
        field, accent = (224, 239, 219), (31, 71, 52)
    elif any(word in name for word in ("TEMP", "THERM", "BALANCE", "MASS", "VOLUME",
                                        "FLOW", "CALOR", "CAPACITY", "COLLECTION")):
        field, accent = (244, 240, 220), (92, 53, 23)
    else:
        field, accent = PAPER, TEAL
    image = Image.new("RGB", (1024, 512), (215, 223, 224))
    draw = ImageDraw.Draw(image)
    top = 124 if precision else 142
    draw.rectangle((0, 0, 1023, top), fill=(227, 233, 233))
    draw.rectangle((21, 27, 27, top-27), fill=accent)
    draw.rounded_rectangle((21, top, 1002, 511), radius=19, fill=field,
                           outline=(62, 76, 78), width=7)
    draw.line((36, top+8, 988, top+8), fill=(149, 168, 163), width=3)
    if len(lines) in (2,3):
        for j in range(1,len(lines)):
            y = int(top + j*(512-top)/len(lines))
            draw.line((36,y,988,y),fill=(182,195,193),width=2)
    return image, draw, accent


def panel_size(text, maximum):
    # Use smaller lettering for idle messages. Never shrink numeric readings.
    if str(text).startswith(("NO ", "AWAIT ", "NOT ", "EMPTY")):
        return min(maximum, 68)
    return maximum


def display_image(title, lines):
    image, draw, accent = readout_plate(title, lines)
    centered(draw, (512, 72), title, panel_font(draw, title, 74, 944, 96), accent)
    step = 338 / max(1, len(lines))
    for i, line in enumerate(lines):
        text = str(line)
        face = panel_font(draw, text, panel_size(text,130 if i == 0 else 86), 944, step*.76)
        centered(draw, (512, 158 + (i+.5)*step), text, face, INK)
    return image


class InstrumentFace:
    def __init__(self, bench, name, center, width, title, lines=(), *, emissive=False,
                 image_theme="light"):
        if image_theme not in {"light", "dark"}:
            raise ValueError("unknown instrument image theme")
        self.bench, self.name, self.title = bench, name, title
        self.center, self.width = tuple(center), width
        self.emissive, self.image_theme = bool(emissive), image_theme
        self.signature = None
        factory = bench.materials.screen if emissive else bench.materials.preview
        self.material = factory(name + 'Display', (1, 1, 1), roughness=.65)
        surface = bench.materials.shaders[name + 'Display']
        base = str(self.material.GetPath())
        reader = UsdShade.Shader.Define(bench.stage, base + '/ST')
        reader.CreateIdAttr('UsdPrimvarReader_float2')
        reader.CreateInput('varname', Sdf.ValueTypeNames.Token).Set('st')
        sampler = UsdShade.Shader.Define(bench.stage, base + '/Texture')
        sampler.CreateIdAttr('UsdUVTexture')
        sampler.CreateInput('sourceColorSpace', Sdf.ValueTypeNames.Token).Set('sRGB')
        sampler.CreateInput('st', Sdf.ValueTypeNames.Float2).ConnectToSource(reader.ConnectableAPI(), 'result')
        sampler.CreateOutput('rgb', Sdf.ValueTypeNames.Float3)
        self.file_input = sampler.CreateInput('file', Sdf.ValueTypeNames.Asset)
        surface.GetInput('diffuseColor').ConnectToSource(sampler.ConnectableAPI(), 'rgb')
        if emissive:
            # A separate sampler scales linear emission without brightening diffuse.
            emission = UsdShade.Shader.Define(bench.stage, base + '/EmissionTexture')
            emission.CreateIdAttr('UsdUVTexture')
            emission.CreateInput('sourceColorSpace', Sdf.ValueTypeNames.Token).Set('sRGB')
            emission.CreateInput('st', Sdf.ValueTypeNames.Float2).ConnectToSource(reader.ConnectableAPI(), 'result')
            # Paper-white panels need only a subtle fill. The two-colour
            # oscilloscope retains its independently calibrated dark profile.
            gain = bench.materials.screen_emission_gain if image_theme == "dark" else (
                .16 if bench.materials.quality == "realtime" else .22)
            emission.CreateInput('scale', Sdf.ValueTypeNames.Float4).Set(Gf.Vec4f(gain, gain, gain, 1))
            emission.CreateOutput('rgb', Sdf.ValueTypeNames.Float3)
            self.emission_file_input = emission.CreateInput('file', Sdf.ValueTypeNames.Asset)
            surface.CreateInput('emissiveColor', Sdf.ValueTypeNames.Color3f).ConnectToSource(
                emission.ConnectableAPI(), 'rgb')
        bench._mesh(name + '/Display', place(geo.quad(width, width / 2), *center,
                    rotations=(('x', 90),)), self.material)
        face_trim(bench, name, center, width)
        self.set(lines)

    def set(self, lines):
        lines = tuple(str(s) for s in lines)
        if lines == self.signature:
            return
        self.signature = lines
        self._bind_image(display_image(self.title, lines), (self.title, lines))

    def set_plot(self, x_values, y_values, *, x_label, y_label, caption="", x_range=None, y_range=None, connect=True, tick_digits=3):
        """Draw supplied public readings as a legible, labelled instrument plot."""
        xs, ys = tuple(float(v) for v in x_values), tuple(float(v) for v in y_values)
        if type(tick_digits) is not int or not 3 <= tick_digits <= 12:
            raise ValueError("plot tick precision must be 3..12 significant digits")
        if len(xs) != len(ys):
            raise ValueError("plot axes must have the same number of readings")
        if x_range is None:
            x_range = (min(xs), max(xs)) if xs else (0.0, 1.0)
        if y_range is None:
            y_range = (min(ys), max(ys)) if ys else (0.0, 1.0)
        x0, x1 = map(float, x_range); y0, y1 = map(float, y_range)
        if x1 <= x0: x1 = x0 + 1.0
        if y1 <= y0: y1 = y0 + 1.0
        signature = ("plot", self.title, xs, ys, str(x_label), str(y_label), str(caption), (x0, x1), (y0, y1), bool(connect), tick_digits)
        if signature == self.signature:
            return
        self.signature = signature
        image = Image.new("RGB", (1024, 512), PAPER)
        draw = ImageDraw.Draw(image)
        # Preserve the measured plot coordinates; fit and align every axis label
        # within its own margin, including signed or scientific notation.
        draw.rectangle((0,0,1023,78), fill=(34,64,76))
        left, top, right, bottom = 112, 128, 980, 406
        def label(x,y,value,w,h,size,ink=INK,anchor="mm"):
            text = str(value)
            if not text:
                return
            face = panel_font(draw,text,size,w,h)
            draw.text((x,y),text,font=face,fill=ink,anchor=anchor)
        label(36,38,self.title,950,55,47,PAPER,"lm")
        label(22,102,y_label,428,32,26,anchor="lm")
        label(994,102,caption,523,31,22,anchor="rm")
        draw.rectangle((left,top,right,bottom),fill=(232,241,242))
        for index in range(6):
            x = left + (right-left)*index/5
            draw.line((x, top, x, bottom), fill=(162,187,193), width=2)
            label(min(x,944),431,f"{x0+(x1-x0)*index/5:.{tick_digits}g}",128,32,23)
        for index in range(5):
            y = bottom - (bottom-top)*index/4
            draw.line((left, y, right, y), fill=(162,187,193), width=2)
            label(102,y,f"{y0+(y1-y0)*index/4:.{tick_digits}g}",99,30,22,anchor="rm")
        draw.line((left, bottom, right, bottom), fill=INK, width=4)
        draw.line((left, top, left, bottom), fill=INK, width=4)
        label(546,479,x_label,892,40,28)
        if xs:
            points = [(left+(x-x0)/(x1-x0)*(right-left), bottom-(y-y0)/(y1-y0)*(bottom-top)) for x,y in zip(xs,ys)]
            if connect and len(points) > 1: draw.line(points, fill=(176, 35, 24), width=5, joint="curve")
            for x,y in points: draw.ellipse((x-4,y-4,x+4,y+4), fill=(176,35,24), outline=(90,20,15))
        else:
            centered(draw, (546, 267), "NO SAMPLES", font(39, bold=True), TEAL)
        self._bind_image(image, signature)

    def set_table(self, rows, *, heading, caption=""):
        """Show up to 27 public sample pairs in three nine-row columns."""
        rows = tuple(tuple(str(v) for v in row) for row in rows)
        if len(rows) > 27 or any(len(row) != 2 for row in rows):
            raise ValueError("a display page accepts at most 27 pairs")
        signature = ("table-v1", self.title, rows, heading, caption)
        if signature == self.signature:
            return
        self.signature = signature
        image = Image.new("RGB", (1024, 512), PAPER)
        draw = ImageDraw.Draw(image)
        draw.rectangle((0,0,1023,102), fill=(217,236,240))
        draw.text((30, 24), self.title, font=font(34, bold=True), fill=(25, 38, 30))
        draw.text((30, 68), str(caption), font=font(25), fill=(25, 38, 30))
        for col in range(3):
            x = 32 + col * 330
            draw.text((x, 109), str(heading), font=font(26, bold=True), fill=(25, 38, 30))
        for i, (xvalue, yvalue) in enumerate(rows):
            x, y = 32 + (i // 9) * 330, 151 + (i % 9) * 37
            draw.text((x, y), xvalue, font=font(30), fill=(14, 26, 18))
            draw.text((x + 156, y), yvalue, font=font(30), fill=(14, 26, 18))
        self._bind_image(image, signature)

    def _bind_image(self, image, signature):
        # Keep public artwork in its source colour space. Bright paper and
        # dark ink remain legible and colour-coded traces remain distinguishable.
        digest = hashlib.sha256(image.tobytes() + repr((image.mode, image.size)).encode()).hexdigest()
        # Exporters can opt into portable task-owned textures. Existing benches
        # retain the content-addressed runtime cache by default.
        directory = Path(getattr(self.bench, 'instrument_texture_dir', None) or
                         getattr(self.bench, 'surface_texture_dir', None) or
                         Path(tempfile.gettempdir()) / 'phybench_instrument_faces_v1')
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / (digest + '.png')
        if not path.exists():
            image.save(path)
        resolver = (getattr(self.bench, 'instrument_texture_resolver', None) or
                    getattr(self.bench, 'surface_texture_resolver', None) or str)
        self.file_input.Set(Sdf.AssetPath(resolver(path)))
        if self.emissive:
            self.emission_file_input.Set(Sdf.AssetPath(resolver(path)))

    def set_image(self, image):
        """Publish supplied public pixels through the same portable emission path."""
        self.signature = None
        self._bind_image(image, ())

    def camera(self, origin=(0, 0, .47)):
        x, y, z = self.center
        distance = self.width * 1.5
        return ([x + origin[0], y - distance + origin[1], z + origin[2]],
                [x + origin[0], y + origin[1], z + origin[2]])
