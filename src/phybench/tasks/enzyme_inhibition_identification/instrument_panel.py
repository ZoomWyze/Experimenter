"""Event-bound photometer faces; contextual curves cannot mint raw receipts."""
from PIL import Image,ImageDraw
from phybench.labkit.textures import font


def event_records(event,byid):
    if not event:return []
    records=[byid.get(k) for k in event['reading_ids']]
    expected=('elapsed_s','absorbance')*3 if event['kind']=='kinetic' else ('absorbance',)
    if len(records)!=len(expected) or any(not r or r.get('event_id')!=event['event_id'] or r.get('instrument')!=key for r,key in zip(records,expected)):return []
    return records


def panel(records,event,kinetic=False):
    image=Image.new('RGB',(1024,512),(247,251,252));d=ImageDraw.Draw(image);ink=(13,34,52)
    d.rounded_rectangle((8,8,1016,504),20,outline=(11,96,106),width=10)
    d.text((26,20),'ACQUIRED KINETIC VALUES' if kinetic else 'ACQUIRED PHOTOMETER',font=font(35,bold=True),fill=ink)
    d.text((26,78),'Event: '+(event['event_id'] if event and records else '--'),font=font(32),fill=ink)
    if not event or not records:
        d.text((26,220),'NO COMPLETE RECORD',font=font(40,bold=True),fill=ink);return image
    if kinetic:
        d.text((26,128),f"S {event['substrate']:.6g} mM   I {event['inhibitor']:.6g} mM   Window {event['duration']:.1f} s",font=font(28),fill=ink)
        d.text((26,179),'Raw IDs = Event:suffix',font=font(28),fill=ink)
        for n in range(3):
            y=230+n*70
            d.text((26,y),f':t{n}   {records[2*n]["value"]:.1f} s',font=font(36,bold=True),fill=ink)
            d.text((470,y),f':a{n}   {records[2*n+1]["value"]:.4f} AU',font=font(36,bold=True),fill=ink)
        d.text((26,451),'Cuvette: '+event['sample_id'],font=font(28),fill=ink)
    else:
        r=records[-1];suffix=':a' if event['kind']=='standard' else ':a2'
        label=f"Certified product {event['concentration_mM']:.6g} mM" if event['kind']=='standard' else 'Kinetic endpoint only'
        d.text((26,150),label,font=font(34),fill=ink)
        d.text((26,242),f'{r["value"]:.4f} AU',font=font(58,bold=True),fill=ink)
        d.text((26,350),'Reading ID = Event'+suffix,font=font(34),fill=ink)
        d.text((26,448),'Division 0.0001 AU / 25 C / fixed pH',font=font(30),fill=ink)
    return image
