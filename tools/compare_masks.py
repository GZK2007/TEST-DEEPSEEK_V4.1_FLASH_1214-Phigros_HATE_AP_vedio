import json,math,os,numpy as np
from PIL import Image,ImageDraw
pose=json.load(open('analysis/block_poses_sample.json'))
for ts,blocks in pose.items():
    t=int(float(ts)); srcp=f'analysis/sec_{t:03d}.png'
    if not os.path.exists(srcp): continue
    src=np.array(Image.open(srcp).convert('RGB')).astype(np.int16)
    red=(src[:,:,0]-np.maximum(src[:,:,1],src[:,:,2])>25)&(src[:,:,0]>50)
    # exclude note red flick? minor.
    W,H=1440,1080
    def mask(sel):
        im=Image.new('L',(W,H),0); d=ImageDraw.Draw(im)
        for b in blocks:
            if not sel(b): continue
            th=math.radians(b['rot']); co,si=math.cos(th),math.sin(th); cx=W/2+b['x']; cy=H/2-b['y']
            corners=[]
            for lx,ly in [(-b['w']/2,-b['h']/2),(b['w']/2,-b['h']/2),(b['w']/2,b['h']/2),(-b['w']/2,b['h']/2)]: corners.append((cx+co*lx+si*ly, cy-si*lx+co*ly))
            d.polygon(corners,fill=255)
        return np.array(im)>0
    mf=mask(lambda b:not b['sub']); mt=mask(lambda b:b['sub']); mu=mf|mt
    variants={'false':mf,'true':mt,'union':mu,'xor':mf^mt,'false&~true':mf&~mt,'false|true?':mf|mt}
    print('t',t,'red cov',round(float(red.mean())*100,1))
    for name,m in variants.items():
        inter=(m&red).sum(); union=(m|red).sum(); print(' ',name,'cov',round(float(m.mean())*100,1),'IoU',round(float(inter/union),3),'precision',round(float(inter/max(m.sum(),1)),3),'recall',round(float(inter/max(red.sum(),1)),3))
