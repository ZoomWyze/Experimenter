"""Task-local full-width five-row detector display; no hidden sample state."""
from PIL import Image,ImageDraw
from phybench.labkit.textures import font

def detector_table(title,rows,caption):
    image=Image.new('RGB',(1024,512),(247,251,252));draw=ImageDraw.Draw(image)
    draw.rounded_rectangle((8,8,1016,504),20,outline=(11,96,106),width=10)
    draw.text((30,22),title,font=font(34,bold=True),fill=(0,84,98))
    draw.text((30,66),caption,font=font(25),fill=(0,84,98))
    for x,text in ((32,'READING ID'),(540,'TIME / min'),(790,'mmol/L')):
        draw.text((x,116),text,font=font(28,bold=True),fill=(0,84,98))
    for i,row in enumerate(rows):
        y=174+i*59
        for x,text in ((32,row['reading_id']),(540,f"{row['time_min']:.3f}"),(790,f"{row['value']:.3f}")):
            draw.text((x,y),text,font=font(32),fill=(13,34,52))
    return image
