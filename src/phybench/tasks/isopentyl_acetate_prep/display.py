"""Render only actual display events onto a physical instrument's texture."""
from PIL import Image, ImageDraw
from phybench.labkit.textures import font

def analyzer_image(state):
    rows = {r['reading_id']:r for r in state.get('displayed',[])}
    event = next((e for e in state.get('assays',[]) if e['index'] == state.get('last_assay')),None)
    im = Image.new('RGB',(1024,512),(247,251,252))
    d = ImageDraw.Draw(im)
    d.rectangle((0,0,1023,126),fill=(217,236,240))
    d.rectangle((0,123,1023,128),fill=(10,118,128))
    d.text((30,22),'CALIBRATED SAMPLE ANALYZER',font=font(43,bold=True),fill=(0,84,98))
    d.text((30,77),'Sample '+(event['sample'] if event else '--'),font=font(34),fill=(13,34,52))
    if not event:
        d.text((86,246),'LOAD INDEPENDENT SAMPLE',font=font(54,bold=True),fill=(13,34,52))
        return im
    for j,(rid,label,digits) in enumerate(zip(event['ids'],('GC ester','GC alcohol','Acid value','Water'),(3,3,2,3))):
        r = rows[rid]
        y = 144+j*84
        d.text((28,y),label,font=font(36),fill=(0,84,98))
        d.text((440,y),f"{r['value']:.{digits}f} {r['unit']}",font=font(43,bold=True),fill=(13,34,52))
    return im

def latest_lines(state, instrument, digits):
    r = next((r for r in reversed(state.get('displayed',[])) if r['instrument'] == instrument),None)
    if not r:
        return ('NO READING',)
    return (f"{r['value']:.{digits}f} {r['unit']}",str(r.get('batch','--')))
