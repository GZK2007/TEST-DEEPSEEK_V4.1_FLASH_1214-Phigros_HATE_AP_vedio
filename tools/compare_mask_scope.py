import json,math,os,numpy as np
from PIL import Image,ImageDraw
pose=json.load(open('analysis/block_poses_sample.json',encoding='utf-8'))
for ts,blocks0 in pose.items():
    t=int(float(ts)); srcp=f'analysis/sec_{t:03d}.png'
    if not os.path.exists(srcp): continue
    src=np.array(Image.open(srcp).convert('RGB')).astype(np.int16)
    red=(src[:,:,0]-np.maximum(src[:,:,1],src[:,:,2])>25)&(src[:,:,0]>50)
    W,H=1440,1080
    def mask(sel):
        im=Image.new('L',(W,H),0); d=ImageDraw.Draw(im)
        for b in blocks0:
            if not sel(b): continue
            th=math.radians(b['rot']); co,si=math.cos(th),math.sin(th); cx=W/2+b['x']; cy=H/2-b['y']
            corners=[(cx+co*lx+si*ly, cy-si*lx+co*ly) for lx,ly in [(-b['w']/2,-b['h']/2),(b['w']/2,-b['h']/2),(b['w']/2,b['h']/2),(-b['w']/2,b['h']/2)]]
            d.polygon(corners,fill=255)
        return np.array(im)>0
    for scope in ['vis','en']:
        bb=[b for b in blocks0 if scope=='vis' or b['en']]
        mf=mask(lambda b:not b['sub'] and (b in bb)); mt=mask(lambda b:b['sub'] and (b in bb))
        for name,m in [('vis_union',mf|mt),('vis_xor',mf^mt),('true',mt),('false',mf)]:
            inter=(m&red).sum(); union=(m|red).sum()
            print(t,scope,name,'cov',round(float(m.mean())*100,1),'iou',round(float(inter/union),3),'prec',round(float(inter/max(m.sum(),1)),3),'rec',round(float(inter/max(red.sum(),1)),3))
    print('red',round(float(red.mean())*100,1))
