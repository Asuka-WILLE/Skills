"""Quick visual comparison of renders at identical data. Requires Pillow."""
import argparse,itertools,math
from PIL import Image,ImageOps,ImageDraw,ImageFilter
from pathlib import Path
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('files',nargs='+',type=Path)
p.add_argument('-o',type=Path,required=True)
a=p.parse_args()
if len(a.files)<2:p.error('Need two or more views')
if a.o.exists():p.error('Use a new output filename')
out=Image.new('RGB',(820,len(a.files)*168),'#1b1716')
d=ImageDraw.Draw(out)
signatures=[]
for i,f in enumerate(a.files):
 with Image.open(f) as im:
  thumb=ImageOps.contain(im.convert('RGB'),(260,144))
 gray=ImageOps.autocontrast(thumb.convert('L'),cutoff=1)
 edge=gray.filter(ImageFilter.FIND_EDGES).crop((1,1,gray.width-1,gray.height-1))
 for j,pic in enumerate((thumb,gray,edge)):
  out.paste(pic,(10+j*270,i*168+19))
 d.text((12,168*i+2),f'{i+1:02}     COLOR                   /                    VALUE                   /                    EDGES',fill='#ff923a')
 small=edge.resize((24,14),Image.Resampling.BOX)
 sig=list(small.get_flattened_data() if hasattr(small,'get_flattened_data') else small.getdata())
 avg=sum(sig)/len(sig)
 signatures.append([x-avg for x in sig])
out.save(a.o)
for i,j in itertools.combinations(range(len(signatures)),2):
 x,y=signatures[i],signatures[j]
 dot=lambda u,v:sum(k*l for k,l in zip(u,v))
 denom=math.sqrt(dot(x,x)*dot(y,y))
 if not denom:print(i+1,j+1,'insufficient edges');continue
 r=dot(x,y)/denom
 print(i+1,j+1,round(r,3),'inspect repeated structure' if r>.75 else '')
