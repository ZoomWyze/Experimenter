"""Exact public readbacks with immutable episode identities."""
from PIL import Image,ImageDraw
from phybench.labkit.textures import font

def paired_panel(title,records,specifications,footer=''):
    image=Image.new('RGB',(1024,512),(247,251,252));d=ImageDraw.Draw(image)
    d.rounded_rectangle((8,8,1016,504),20,outline=(11,96,106),width=10)
    d.text((28,24),title,font=font(40,bold=True),fill=(0,84,98))
    rows={r['instrument']:r for r in records}
    for n,(key,label,format_,unit) in enumerate(specifications):
        r=rows.get(key);y=110+150*n
        d.text((28,y),label,font=font(29),fill=(13,34,52))
        d.text((350,y),f"{r['value']:{format_}} {unit}" if r else 'NO RECORD',font=font(40,bold=True),fill=(13,34,52))
        d.text((28,y+65),'Reading ID: '+str(r.get('reading_id','--') if r else '--'),font=font(28),fill=(13,34,52))
    d.text((28,444),footer,font=font(26),fill=(0,84,98))
    return image

def decay_panel(records):
    image=Image.new('RGB',(1024,512),(247,251,252));d=ImageDraw.Draw(image)
    d.rounded_rectangle((8,8,1016,504),20,outline=(11,96,106),width=10)
    d.text((28,20),'RECORDED FREE DECAY',font=font(36,bold=True),fill=(0,84,98))
    for x,label in ((24,'Time (s)'),(150,'Time reading ID'),(510,'A (mm)'),(650,'Amplitude reading ID')):
        d.text((x,76),label,font=font(23),fill=(0,84,98))
    times=[r for r in records if r['instrument']=='decay_time_s']
    amps=[r for r in records if r['instrument']=='decay_amplitude_mm']
    for n,(t,a) in enumerate(zip(times[-9:],amps[-9:])):
        y=120+39*n
        for x,text,size in ((24,f"{t['value']:.2f}",26),(150,str(t.get('reading_id','--')),22),
            (510,f"{a['value']:.3f}",26),(650,str(a.get('reading_id','--')),22)):
            d.text((x,y),text,font=font(size),fill=(13,34,52))
    return image
