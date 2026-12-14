import json,os
from PIL import Image,ImageDraw
notes=json.load(open('analysis/hit_positions.json',encoding='utf-8'))
frames={20:'analysis/sec_020.png',60:'analysis/sec_060.png',120:'analysis/sec_120.png',160:'analysis/sec_160.png',163:'analysis/sec_163.png',165:'analysis/sec_165.png',6:'frame_006.0.png',4:'frame_004.0.png',2:'frame_002.0.png',10:'frame_010.0.png'}
for t,p in frames.items():
    if not os.path.exists(p): print('missing',p); continue
    im=Image.open(p).convert('RGB'); d=ImageDraw.Draw(im)
    sel=[n for n in notes if abs(n['sec']-t)<=0.12]
    for n in sel:
        x,y=n['noteX'],n['noteY']; r=18 if n['type']!=3 else 26
        col={1:(0,255,0),2:(255,255,0),3:(255,0,255),4:(0,255,255)}[n['type']]
        d.ellipse([x-r,y-r,x+r,y+r],outline=col,width=4)
        d.line([x-5,y,x+5,y],fill=col,width=2); d.line([x,y-5,x,y+5],fill=col,width=2)
    d.text((10,40),f't={t} markers={len(sel)}',fill=(255,255,255))
    im.save(f'analysis/check_overlay_{t:03d}.png')
    print(t,[(round(n['sec'],3),int(n['type']),round(n['noteX']),round(n['noteY'])) for n in sel])
