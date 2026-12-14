import json,math,os,numpy as np
from PIL import Image,ImageDraw
pose=json.load(open('analysis/block_poses_sample.json'))
for ts,blocks in pose.items():
    t=int(float(ts)); srcp=f'analysis/sec_{t:03d}.png'
    if not os.path.exists(srcp): continue
    src=np.array(Image.open(srcp).convert('RGB')).astype(np.int16)
    red=(src[:,:,0]-np.maximum(src[:,:,1],src[:,:,2])>25)&(src[:,:,0]>50)
    W,H=1440,1080
    def mask(sel):
        im=Image.new('L',(W,H),0); d=ImageDraw.Draw(im)
        for b in blocks:
            if not sel(b): continue
            th=math.radians(b['rot']); co,si=math.cos(th),math.sin(th); cx=W/2+b['x']; cy=H/2-b['y']
            corners=[(cx+co*lx+si*ly, cy-si*lx+co*ly) for lx,ly in [(-b['w']/2,-b['h']/2),(b['w']/2,-b['h']/2),(b['w']/2,b['h']/2),(-b['w']/2,b['h']/2)]]
            d.polygon(corners,fill=255)
        return np.array(im)>0
    mf=mask(lambda b:not b['sub']); mt=mask(lambda b:b['sub'])
    variants={'true&~false':mt&~mf,'false&~true':mf&~mt,'true-anyfalse':mt&~mf,'true_xor_false':mt^mf,'true|false':mt|mf}
    def best(m):
        inter=(m&red).sum(); union=(m|red).sum(); return float(inter/union),float(inter/max(m.sum(),1)),float(inter/max(red.sum(),1))
    print('t',t,'red',round(float(red.mean())*100,1),'true',round(float(mt.mean())*100,1),'false',round(float(mf.mean())*100,1))
    for n,m in variants.items():
        iou,pr,re=best(m); print(' ',n,'cov',round(float(m.mean())*100,1),'IoU',round(iou,3),'prec',round(pr,3),'rec',round(re,3))
