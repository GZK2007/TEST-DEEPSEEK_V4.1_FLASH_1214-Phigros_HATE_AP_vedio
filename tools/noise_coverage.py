import numpy as np, json, math
from PIL import Image, ImageDraw
# binary reader
data=open('analysis/enabled_blocks.bin','rb').read(); off=0; frames=[]
for f in range(5250):
    n=np.frombuffer(data,dtype='<u4',count=1,offset=off)[0]; off+=4
    rec=np.frombuffer(data,dtype=np.dtype([('x','<f4'),('y','<f4'),('w','<f4'),('h','<f4'),('rot','<f4'),('sub','u1'),('pad','V3')]),count=int(n),offset=off); off+=int(n)*24
    frames.append(rec)
print('parsed',len(frames), 'bytes left',len(data)-off)
def corners(b,W=1440,H=1080):
    th=math.radians(float(b['rot'])); co,si=math.cos(th),math.sin(th); cx=W/2+float(b['x']); cy=H/2-float(b['y']); w=float(b['w']); h=float(b['h'])
    return [(cx+co*lx+si*ly, cy-si*lx+co*ly) for lx,ly in [(-w/2,-h/2),(w/2,-h/2),(w/2,h/2),(-w/2,h/2)]]
def mask(f,scale=4,scope='xor'):
    W,H=1440,1080; im=Image.new('L',(W//scale,H//scale),0); d=ImageDraw.Draw(im)
    for b in frames[f]:
        if scope=='true' and not b['sub']: continue
        pts=[(x/scale,y/scale) for x,y in corners(b,W,H)]
        d.polygon(pts,fill=255)
    return np.array(im)>0
ns=json.load(open('analysis/hit_positions.json',encoding='utf-8'))
# note frames and targets
by={}
for n in ns: by.setdefault(round(n['sec']*30),[]).append(n)
covs=[]; hits=[]
smallmeans=[]
for f in range(5250):
    if len(frames[f])==0:
        covs.append(0.0); continue
    # coarse mask at scale 4
    m=mask(f,4); cov=float(m.mean()); covs.append(cov)
    # notes at frame -> are targets in noise (at full-res nearest check)
    for n in by.get(f,[]):
        x=n['noteX']; y=n['noteY']; px=min(1439,max(0,int(x))); py=min(1079,max(0,int(y)))
        # use 4x downsample OR full polygon test
        inside=False
        for b in frames[f]:
            th=math.radians(float(b['rot'])); co,si=math.cos(th),math.sin(th); dx=x-(720+float(b['x'])); dy=y-(540-float(b['y']))
            lx=co*dx-si*dy; ly=si*dx+co*dy
            if abs(lx)<=float(b['w'])/2 and abs(ly)<=float(b['h'])/2: inside=True; break
        hits.append((f,n['sec'],n['type'],x,y,inside))
covs=np.array(covs)
print('coverage mean %.3f max %.3f; frames >0: %d >25%%: %d >50%%: %d >75%%: %d >90%%: %d >99%%: %d'%(covs.mean(),covs.max(),(covs>0).sum(),(covs>0.25).sum(),(covs>0.5).sum(),(covs>0.75).sum(),(covs>0.9).sum(),(covs>0.99).sum()))
# print timeline segments around high coverage
for th in [0.5,0.75,0.9]:
    seg=[]; start=None
    for f,c in enumerate(covs):
        if c>th and start is None: start=f
        if c<=th and start is not None: seg.append((start/30,f/30)); start=None
    if start is not None: seg.append((start/30,5250/30))
    print('segments >',th, len(seg), seg[:40])
print('note hits in noise',sum(1 for h in hits if h[5]),'of',len(hits),'frames',len(set(h[0] for h in hits)))
bytype={}
for h in hits: bytype.setdefault(h[2],[0,0]); bytype[h[2]][1]+=1; bytype[h[2]][0]+=h[5]
print('bytype in_noise/total',bytype)
for h in hits:
    if h[5]: print('in noise',h)

