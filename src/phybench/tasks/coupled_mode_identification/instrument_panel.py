"""Four immutable public displays with complete episode reading identities."""
from PIL import Image, ImageDraw
from phybench.labkit.textures import font
from .contract import CHANNELS

def lockin_panel(records):
    image=Image.new('RGB',(1024,512),(247,251,252));draw=ImageDraw.Draw(image)
    draw.rounded_rectangle((8,8,1016,504),20,outline=(11,96,106),width=10)
    draw.text((28,24),'TWO PROBE LOCK-IN',font=font(40,bold=True),fill=(0,84,98))
    for x,label in ((28,'Component'),(280,'Displacement'),(610,'Reading ID')):
        draw.text((x,80),label,font=font(25),fill=(0,84,98))
    labels=('Probe 1 real','Probe 1 imag','Probe 2 real','Probe 2 imag')
    lookup={r['instrument']:r for r in records}
    for index,(key,label) in enumerate(zip(CHANNELS,labels)):
        row=lookup.get(key);y=140+index*85
        draw.text((28,y+8),label,font=font(29),fill=(13,34,52))
        draw.text((280,y),f"{row['value']:.3f} mm" if row else '--',font=font(38,bold=True),fill=(13,34,52))
        draw.text((610,y+10),row['reading_id'] if row else 'NO RECORD',font=font(26),fill=(13,34,52))
    return image
