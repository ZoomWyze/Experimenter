"""Immutable complex acquisition and event-derived IDs on the physical meter."""
from PIL import Image,ImageDraw
from phybench.labkit.textures import font

def impedance_panel(records,event):
    image=Image.new('RGB',(1024,512),(247,251,252));d=ImageDraw.Draw(image)
    d.rounded_rectangle((8,8,1016,504),20,outline=(11,96,106),width=10)
    d.text((26,18),'ACQUIRED COMPLEX IMPEDANCE',font=font(36,bold=True),fill=(0,84,98))
    d.text((26,74),'Event: '+(event.get('event_id','--') if event else '--'),font=font(34),fill=(13,34,52))
    lookup={r['instrument']:r for r in records}
    for n,(key,label,fmt,unit,suffix) in enumerate((('frequency_hz','Frequency','.4f','Hz','f'),('z_real','Real Z','.1f','ohm','r'),('z_imag','Imaginary Z','.1f','ohm','i'))):
        r=lookup.get(key);y=140+80*n
        d.text((26,y+10),label,font=font(33),fill=(13,34,52))
        d.text((330,y),f"{r['value']:{fmt}} {unit}" if r else 'NO RECORD',font=font(45,bold=True),fill=(13,34,52))
        d.text((925,y+12),':'+suffix,font=font(30),fill=(13,34,52))
    caption=(f"Acquired: {event.get('kind','--')}   AC {event['amplitude']:.2f} mV" if event else 'NO ACQUISITION')
    d.text((26,394),caption,font=font(32),fill=(0,84,98))
    d.text((26,455),'Reading IDs: Event:f / Event:r / Event:i',font=font(31),fill=(0,84,98))
    return image
