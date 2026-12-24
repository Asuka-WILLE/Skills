"""Compare a reference to one or more cropped instrument screenshots. Requires Pillow."""
from pathlib import Path
from PIL import Image,ImageOps,ImageDraw,ImageStat
import argparse
p=argparse.ArgumentParser(description=__doc__)
p.add_argument("images",nargs="+",type=Path)
p.add_argument("-o",required=True,type=Path)
a=p.parse_args()
if len(a.images)<2:p.error("Provide reference and candidate")
if a.o.exists():p.error("Choose a new output file")
dst=Image.new("RGB",(480*len(a.images),508),"#211e1b")
draw=ImageDraw.Draw(dst)
for i,file in enumerate(a.images):
 im=Image.open(file).convert("RGB")
 small=ImageOps.contain(im,(472,326))
 x=i*480
 dst.paste(small,(x+4,8+(326-small.height)//2))
 thumb=ImageOps.contain(im,(156,111))
 dst.paste(thumb,(x+4,364))
 hue=im.convert("HSV")
 area=im.width*im.height
 dark=sum(hue.getchannel("V").histogram()[:49])/area
 chroma=sum(hue.getchannel("S").histogram()[128:])/area
 light=ImageStat.Stat(im.convert("L")).mean[0]
 draw.text((x+170,362),f'#{i}   {im.width} x {im.height}\nV <= 48       {dark:.1%}\nS >= 128      {chroma:.1%}\nMean luma     {light:.1f}',fill="white",spacing=6)
 pal=im.resize((240,160)).quantize(7,method=2)
 left=x+4
 for count,k in sorted(pal.getcolors(),reverse=True):
  width=round(470*count/(240*160))
  if width:draw.rectangle((left,482,left+width-1,499),fill=tuple(pal.getpalette()[3*k:3*k+3]))
  left+=width
 print(i,file,round(dark,3),round(chroma,3),round(light,1))
dst.save(a.o)
