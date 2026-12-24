"""Precision instrument faces opted into by the diagnosis tasks only.

The input is an already quantized display event. No truth or model evaluation is
performed here. Layout metrics are retained for deterministic clipping checks.
"""
from PIL import Image,ImageDraw
from .instrument_face import InstrumentFace, PAPER, INK, readout_plate, panel_size
from .textures import font


def fitted_text(draw,text,box,maximum=72,minimum=18,bold=False,ink=INK):
    left,top,right,bottom=box
    for size in range(maximum,minimum-1,-1):
        face=font(size,bold=bold);bounds=draw.textbbox((0,0),str(text),font=face)
        if bounds[2]-bounds[0]<=right-left and bounds[3]-bounds[1]<=bottom-top:break
    else:raise ValueError('instrument text does not fit its calibrated display panel')
    x=left+(right-left-bounds[2]+bounds[0])/2-bounds[0]
    y=top+(bottom-top-bounds[3]+bounds[1])/2-bounds[1]
    draw.text((x,y),str(text),font=face,fill=ink)
    return dict(text=str(text),font_px=size,box=list(box),ink_box=[x+bounds[0],y+bounds[1],x+bounds[2],y+bounds[3]])


class PrecisionFace(InstrumentFace):
    def set(self,lines):
        lines=tuple(map(str,lines))
        if lines==self.signature:return
        if len(lines)>6:raise ValueError('precision panel has at most six lines')
        self.signature=lines
        image,draw,accent=readout_plate(self.title,lines,precision=True)
        self.layout_metrics=[fitted_text(draw,self.title,(37,8,987,112),74,bold=True,ink=accent)]
        height=366/max(1,len(lines))
        for i,line in enumerate(lines):
            box=(36,134+i*height,988,130+(i+1)*height)
            self.layout_metrics.append(fitted_text(draw,line,box,panel_size(line,124 if i==0 else 84),bold=True))
        self._bind_image(image,('precision-face-v2',self.title,lines))

    def set_table(self,rows,*,heading,caption=''):
        rows=tuple(tuple(map(str,row)) for row in rows)
        if len(rows)>24 or any(len(row)!=2 for row in rows):raise ValueError('precision table accepts at most 24 pairs')
        signature=('precision-table-v2',self.title,rows,heading,caption)
        if signature==self.signature:return
        self.signature=signature
        image=Image.new('RGB',(1536,864),PAPER);draw=ImageDraw.Draw(image)
        draw.rectangle((0,0,1535,129),fill=(217,236,240))
        self.layout_metrics=[fitted_text(draw,self.title,(24,16,1512,76),48,bold=True),fitted_text(draw,caption,(24,80,1512,128),32)]
        columns=2 if len(rows)>12 else 1
        for col in range(columns):
            x=24+col*744
            self.layout_metrics.append(fitted_text(draw,heading,(x,132,x+720,186),34,bold=True))
        for i,(xvalue,yvalue) in enumerate(rows):
            col=i//12;index=i%12;x=24+col*744;y=192+index*53
            self.layout_metrics.extend([fitted_text(draw,xvalue,(x,y,x+326,y+48),39),fitted_text(draw,yvalue,(x+330,y,x+720,y+48),42)])
        self._bind_image(image,signature)
