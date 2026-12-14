import numpy as np
from PIL import Image
for t in [160,163,165,167,169]:
    src=np.array(Image.open(f'analysis/sec_{t:03d}.png').convert('RGB')).astype(np.int16)
    red=(src[:,:,0]-np.maximum(src[:,:,1],src[:,:,2])>25)&(src[:,:,0]>50)
    row=red.mean(axis=1)
    segs=[]; inS=False
    for y,v in enumerate(row):
        if v>0.4 and not inS: start=y; inS=True
        if inS and (v<=0.4 or y==1079):
            segs.append((start,y-1,round(float(row[start:y].mean()),2))); inS=False
    print(t,'segments >40% red rows:',segs)
    for y in [100,300,450,500,550,600,620,650,700,740,760,800,900,1000]: print(' ',y,round(float(row[y]),2),end=';')
    print()
