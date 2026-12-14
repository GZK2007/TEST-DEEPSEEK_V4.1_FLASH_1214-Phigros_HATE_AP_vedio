import json, math, numpy as np
FPS=30; NFR=5250; W=1440; H=1080
# ---- load noise records ----
data=open('analysis/enabled_blocks.bin','rb').read()
rec_dtype=np.dtype([('x','<f4'),('y','<f4'),('w','<f4'),('h','<f4'),('rot','<f4'),('sub','u1'),('pad','V3')])
frames=[]; off=0
for f in range(NFR):
    n=int(np.frombuffer(data,dtype='<u4',count=1,offset=off)[0]); off+=4
    r=np.frombuffer(data,dtype=rec_dtype,count=n,offset=off); off+=n*24
    frames.append(r)
print('noise frames loaded',len(frames))
def noise_dist_ok(x,y,f,R):
    # return True if point center not within R of any enabled block and inside playable screen margins
    if x < 16 or x > W-16 or y < 12 or y > H-8:
        return False
    rec=frames[f]
    for b in rec:
        th=math.radians(float(b['rot'])); co=math.cos(th); si=math.sin(th)
        cx=W/2+float(b['x']); cy=H/2-float(b['y'])
        dx=x-cx; dy=y-cy
        lx=co*dx - si*dy; ly=si*dx + co*dy
        ex=max(abs(lx)-float(b['w'])/2,0.0); ey=max(abs(ly)-float(b['h'])/2,0.0)
        if ex*ex+ey*ey < R*R:
            return False
    return True
PAD_GAME=22.0  # finger pad safety radius in game coords (~23px final)
def find_safe_on_corridor(f,x,y,rot,radius=PAD_GAME,maxs=620,step=3.0):
    # judge-line tangent (cos,sin); normal = (-sin,cos). Try both directions along normal.
    nx=-math.sin(rot); ny=math.cos(rot)
    # prefer direction with positive y (screen down); if line near vertical, both equal preference
    dirs=[(nx,ny),(-nx,-ny)]
    if ny < -0.2: dirs=[(-nx,-ny),(nx,ny)]
    elif abs(ny)<=0.2:
        # vertical line: prefer direction toward screen center? both later sorted by distance
        pass
    best=None
    for di,(dx,dy) in enumerate(dirs):
        # sample s; s=0 is current
        s=0.0
        while s<=maxs:
            px=x+dx*s; py=y+dy*s
            if px<12 or px>W-12 or py<10 or py>H-8:
                break
            if noise_dist_ok(px,py,f,radius):
                cost=s + (di*0.5 if dirs[0][1] >= -0.2 and di==1 else 0)
                if best is None or cost < best[0]:
                    best=(cost,px,py,s,dx,dy)
                break
            s+=step
    return best
# load notes
notes=json.load(open('analysis/hit_positions.json',encoding='utf-8'))
out=[]
counts={'unchanged':0,'shifted':0,'no_safe':0}
for idx,n in enumerate(notes):
    f=int(round(n['sec']*FPS)); f=min(NFR-1,max(0,f))
    x=n['noteX']; y=n['noteY']; rot=n['linePose']['rot']; typ=n['type']
    sec=n['sec']; hold=n.get('holdSec',0) or 0
    endF=int(round((sec+hold)*FPS)) if typ==3 else f
    endF=min(NFR-1,max(f,endF))
    # Is nominal safe? use pad radius; we require safe for contact
    nom_safe=noise_dist_ok(x,y,f,PAD_GAME)
    best=find_safe_on_corridor(f,x,y,rot)
    if best is None:
        # relax radius and border, search up to 900
        best=find_safe_on_corridor(f,x,y,rot,radius=14.0,maxs=900,step=2.0)
    if best is None:
        # last resort: nominal point
        tx,ty=x,y; s=0; shifted=False; no_safe=True
    else:
        _,tx,ty,s,dx,dy=best; shifted=(s>0.01); no_safe=False
    if not nom_safe and not shifted: no_safe=True
    counts['no_safe']+=int(no_safe); counts['shifted']+=int(shifted); counts['unchanged']+=int(not nom_safe and not shifted)
    # gesture/contact path
    path=[]  # list of [frame,x,y]
    if typ==3:
        # hold: per-frame maintaining safe point; start with the safe target
        cx,cy=tx,ty
        for ff in range(f,endF+1):
            if ff==f:
                px,py=tx,ty
            elif noise_dist_ok(cx,cy,ff,PAD_GAME*0.88):
                px,py=cx,cy
            else:
                b2=find_safe_on_corridor(ff,cx,cy,rot,radius=PAD_GAME*0.88,maxs=260,step=3.0)
                if b2 is not None:
                    _,px,py,_,_,_=b2
                else:
                    px,py=cx,cy
            path.append([ff,round(px,3),round(py,3)]); cx,cy=px,py
        cstart=f; cend=endF
    elif typ==2:
        # drag: short tangential slide through the target across -1,0,+1
        tangent=(math.cos(rot),math.sin(rot))
        chosen=None; chosen_disp=0
        for disp in (24.0,18.0,12.0,0.0):
            if disp==0:
                chosen_disp=0; chosen=tangent; break
            for sgn in (1,-1):
                pts=[]
                ok=True
                for ff,off in ((f-1,-disp),(f,0.0),(f+1,disp)):
                    if ff<0 or ff>=NFR: ok=False; break
                    px=tx+sgn*tangent[0]*off; py=ty+sgn*tangent[1]*off
                    if not noise_dist_ok(px,py,ff,PAD_GAME*0.80) or px<10 or px>W-10 or py<8 or py>H-6: ok=False; break
                    pts.append([ff,round(px,3),round(py,3)])
                if ok: chosen=tangent; chosen_sgn=sgn; chosen_disp=disp; path=pts; break
            if chosen is not None and chosen_disp>0: break
        if not path:
            # fallback: only hit frame connection
            path=[[f,round(tx,3),round(ty,3)]]
            cstart=f; cend=f
        else:
            cstart=f-1; cend=f+1
    elif typ==4:
        # flick: swipe away from palm (prefer upward) over 2 frames
        up=math.radians(-90); dirs=[-90,-70,-110,-50,-130,180,0,90]
        chosen=None
        for deg in dirs:
            ang=math.radians(deg); dx=math.cos(ang); dy=math.sin(ang)
            pts=[]; ok=True
            for ff,off in ((f,0.0),(f+1,0.55),(f+2,1.0)):
                if ff>=NFR: ok=False; break
                # displacement at dist 105 game px
                px=tx+dx*off*105; py=ty+dy*off*105
                if not noise_dist_ok(px,py,ff,PAD_GAME*0.85) or px<10 or px>W-10 or py<8 or py>H-6: ok=False; break
                pts.append([ff,round(px,3),round(py,3)])
            if ok: chosen=deg; path=pts; break
        if not path:
            path=[[f,round(tx,3),round(ty,3)]]; cstart=f; cend=f; chosen=None
        else:
            cstart=f; cend=f+2
    else:
        path=[[f,round(tx,3),round(ty,3)]]; cstart=f; cend=f
    out.append({
        'id':idx,'line':n['line'],'below':bool(n['below']),'type':typ,'time':n['time'],'sec':sec,
        'frame':f,'endFrame':endF,'holdSec':hold,'contactStart':cstart,'contactEnd':cend,
        'positionX':n['positionX'],'nominalX':round(x,3),'nominalY':round(y,3),
        'x':round(tx,3),'y':round(ty,3),'shift':round(s,2) if best else 0.0,'shifted':bool(shifted),
        'noSafe':bool(no_safe),'rot':rot,
        'path':path
    })
json.dump(out,open('analysis/note_targets.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('counts',counts)
# concise summary
import collections
print('type path start/end',collections.Counter((o['type'],o['contactStart']==o['frame'],o['contactEnd']-o['contactStart']) for o in out))
print('shift distances: max',max(o['shift'] for o in out),'mean shifted',np.mean([o['shift'] for o in out if o['shifted']]) if any(o['shifted'] for o in out) else 0)
print('noSafe examples',[(o['id'],o['sec'],o['type'],o['nominalX'],o['nominalY']) for o in out if o['noSafe']][:20])
# time histogram of shifted notes
shift=[o for o in out if o['shifted']]
for a in range(0,175,10):
    c=sum(1 for o in shift if a<=o['sec']<a+10)
    if c: print('shifted',a,a+10,c)
# check path lengths / all paths contain hit frame
missing=[o['id'] for o in out if not any(p[0]==o['frame'] for p in o['path'])]
print('paths missing hit frame',missing[:10],len(missing))
