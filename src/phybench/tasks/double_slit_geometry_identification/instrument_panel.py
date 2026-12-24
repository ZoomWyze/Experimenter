"""Public values and derivable full record IDs on the physical instrument faces."""
from PIL import Image,ImageDraw
from phybench.labkit.textures import font


def sample_panel(records,event_id,page):
    image=Image.new('RGB',(1024,512),(247,251,252));d=ImageDraw.Draw(image)
    d.rounded_rectangle((8,8,1016,504),20,outline=(11,96,106),width=10)
    d.text((24,18),'RECORDED DETECTOR SAMPLES',font=font(33,bold=True),fill=(0,84,98))
    d.text((24,62),f'Event: {event_id or "--"}   page {page+1}/3',font=font(28),fill=(0,84,98))
    intensity={r['sample_index']:r for r in records if r['instrument']=='intensity'}
    positions={r['sample_index']:r for r in records if r['instrument']=='screen_position_mm'}
    for col in range(3):
        d.text((24+col*332,107),'NN    y (mm)    I (rel)',font=font(25,bold=True),fill=(0,84,98))
    for j,index in enumerate(range(page*27,(page+1)*27)):
        x=24+(j//9)*332;y=147+(j%9)*35
        if index not in intensity or index not in positions:continue
        for dx,text in ((0,f'{index:02d}'),(65,f"{positions[index]['value']:+.1f}"),(190,f"{intensity[index]['value']:.3f}")):
            d.text((x+dx,y),text,font=font(29),fill=(13,34,52))
    d.text((24,466),'IDs = Event:yNN (position) / Event:INN (intensity)',font=font(26),fill=(0,84,98))
    return image


def control_panel(title,record,format_,unit,current):
    image=Image.new('RGB',(1024,512),(247,251,252));d=ImageDraw.Draw(image)
    d.rounded_rectangle((8,8,1016,504),20,outline=(11,96,106),width=10)
    d.text((28,28),title,font=font(55,bold=True),fill=(0,84,98))
    d.text((28,114),'LATEST ACQUIRED CONTROL',font=font(30),fill=(0,84,98))
    d.text((28,172),f"{record['value']:{format_}} {unit}" if record else 'NO RECORD',font=font(76,bold=True),fill=(13,34,52))
    d.text((28,279),'Reading ID: '+(record['reading_id'] if record else '--'),font=font(32),fill=(13,34,52))
    d.text((28,384),f'Current setting: {current:{format_}} {unit}',font=font(34),fill=(0,84,98))
    d.text((28,447),'Reopening does not reacquire.',font=font(27),fill=(0,84,98))
    return image
