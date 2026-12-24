"""Calibrated phase-camera instrument face, not a synthetic scene observation."""
import hashlib
import tempfile
from pathlib import Path
from PIL import Image, ImageDraw
from phybench.labkit.textures import font


def phase_image(values, phase, sample):
    im = Image.new('RGB', (1600, 1800), (247, 251, 252))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, 1599, 150), fill=(217,236,240))
    d.text((50, 24), f'PHASE CAMERA  {phase} deg   SAMPLE {sample}', font=font(48, bold=True), fill='black')
    d.text((50, 92), '25 points | x/L = index / 24 | y in mm', font=font(42), fill='black')
    if values is None:
        d.text((160, 785), 'WAIT FOR ACQUISITION', font=font(86,bold=True), fill=(0,84,98))
        return im
    bound = max(.1, max(abs(float(y)) for y in values) * 1.15)
    d.text((70, 155), f'Plot +/- {bound:.2f} mm | resolution 0.02 mm', font=font(38), fill='black')
    d.rectangle((100, 220, 1500, 490), outline='black', width=3)
    d.line((100, 355, 1500, 355), fill=(100, 110, 100), width=2)
    points = [(100+i*1400/24, 355-float(v)*125/bound) for i,v in enumerate(values)]
    d.line(points, fill=(15, 65, 145), width=5)
    for x,y in points:
        d.ellipse((x-5,y-5,x+5,y+5), fill=(15,65,145))
    d.text((70, 506), f'SAMPLE {sample} | PHASE {phase} deg | mm | index / 24',
           font=font(34,bold=True), fill='black')
    # The table close-up includes this identity and every point without paging.
    for i,v in enumerate(values):
        column,row = divmod(i,13)
        x,y = 70+column*780, 560+row*90
        d.text((x,y+12), f'{i:02d}', font=font(48,bold=True), fill=(35,45,40))
        d.text((x+150,y), f'{float(v):+.2f}', font=font(68,bold=True), fill='black')
    return im


def phase_texture(values, phase, sample):
    digest = hashlib.sha256(repr((values,phase,sample)).encode()).hexdigest()
    directory = Path(tempfile.gettempdir())/'phybench_string_phase_v4'
    directory.mkdir(parents=True, exist_ok=True)
    path = directory/(digest+'.png')
    if not path.exists():
        phase_image(values,phase,sample).save(path)
    return path
