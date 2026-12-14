import json,math,os,numpy as np
from PIL import Image,ImageDraw
pose=json.load(open('analysis/block_poses_sample.json'))
for ts,blocks0 in pose.items():
    t=int(float(ts)); srcp=f'analysis/sec_{t:03d}.png'
    if not os.path.exists(srcp): continue
    blocks=[b for b in blocks0 if b['en']]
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
    variants={'enabled_union':mf|mt,'enabled_true':mt,'enabled_false':mf,'en_true&~false':mt&~mf,'en_xor':mt^mf,'en_true|false_maybe':mt|mf}
    print('t',t,'enabled',len(blocks),'red',round(float(red.mean())*100,1),'true',round(float(mt.mean())*100,1),'false',round(float(mf.mean())*100,1))
    for n,m in variants.items():
        inter=(m&red).sum(); union=(m|red).sum(); print(' ',n,'cov',round(float(m.mean())*100,1),'IoU',round(float(inter/union),3),'prec',round(float(inter/max(m.sum(),1)),3),'rec',round(float(inter/max(red.sum(),1)),3))
    # save union overlay
    if t in (163,165):
        im=Image.open(srcp).convert('RGBA'); ov=Image.new('RGBA',(W,H),(0,255,0,0)); ov.putalpha(Image.fromarray(((mf|mt)*110).astype('uint8'))); Image.alpha_composite(im,ov).save(f'analysis/en_overlay_{t:03d}.png')
