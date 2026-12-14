import json,math,os,numpy as np
from PIL import Image,ImageDraw
pose=json.load(open('analysis/block_poses_sample.json'))
for ts,blocks in pose.items():
    t=float(ts); W,H=1440,1080
    mask_false=Image.new('L',(W,H),0); mask_true=Image.new('L',(W,H),0)
    allmask=Image.new('L',(W,H),0)
    df=ImageDraw.Draw(mask_false); dt=ImageDraw.Draw(mask_true); da=ImageDraw.Draw(allmask)
    for b in blocks:
        th=math.radians(b['rot']); co,si=math.cos(th),math.sin(th); cx=W/2+b['x']; cy=H/2-b['y']
        corners=[]
        for lx,ly in [(-b['w']/2,-b['h']/2),(b['w']/2,-b['h']/2),(b['w']/2,b['h']/2),(-b['w']/2,b['h']/2)]:
            corners.append((cx+co*lx+si*ly, cy-si*lx+co*ly))
        d=dt if b['sub'] else df
        d.polygon(corners,fill=255); da.polygon(corners,fill=255)
    af=np.array(mask_false)>0; at=np.array(mask_true)>0; aa=np.array(allmask)>0
    parity=af ^ at
    cov=parity.mean(); covall=aa.mean(); covf=af.mean(); covt=at.mean()
    print(ts,'n',len(blocks),'parity cov',round(float(cov)*100,1),'allunion',round(float(covall)*100,1),'false',round(float(covf)*100,1),'true',round(float(covt)*100,1))
    srcp=f'analysis/sec_{int(t):03d}.png'
    if os.path.exists(srcp):
        im=Image.open(srcp).convert('RGBA')
        overlay=Image.new('RGBA',(W,H),(255,0,0,0)); overlay.putalpha(Image.fromarray((parity*115).astype('uint8')))
        im=Image.alpha_composite(im,overlay); im.save(f'analysis/mask_overlay_{int(t):03d}.png')
    Image.fromarray((parity*255).astype('uint8')).save(f'analysis/blockmask_{int(t):03d}.png')
