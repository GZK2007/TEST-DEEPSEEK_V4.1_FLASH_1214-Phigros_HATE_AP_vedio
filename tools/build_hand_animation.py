"""Build per-frame fingertip trajectories from the fixed choreography assignments.

Outputs analysis/hand_animation.npz:
  palm        (N,2,2)  final-pixel palm centres, index 0=left,1=right
  tips        (N,10,2) final-pixel fingertip positions
  heights     (N,10)   pseudo height 0..1 (0 = touching screen)
  contact     (N,10)   fingertip is pressing a note
  contact_note(N,10)   note id (int16, -1 none)
  active      (N,10)   1 if the finger is the designated finger of a note
"""
import json, math, sys, argparse
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).parent))
from hand_model import (FINGER_SPECS, HOME_C, REST_ANGLE, REST_EXT, MIN_EXT,
                        game_to_final, rest_tip, base_pos, project_palm, solve_palm,
                        SCREEN_X0, SCREEN_Y0, SCALE, GAME_W, GAME_H,
                        CANVAS_W, CANVAS_H, PALM_HALF_W, PALM_HALF_H)

NFR = 5250
FPS = 30
LEFT = [0,1,2,3,4]
RIGHT = [5,6,7,8,9]
SIDES = {'L': 0, 'R': 1}

# ---------- noise loader (same record layout as build_targets.py) ----------
REC_DT = np.dtype([('x','<f4'),('y','<f4'),('w','<f4'),('h','<f4'),('rot','<f4'),('sub','u1'),('pad','V3')])
def load_noise():
    data = open(ROOT/'analysis/enabled_blocks.bin','rb').read()
    frames=[]; off=0
    for f in range(NFR):
        n=int(np.frombuffer(data,dtype='<u4',count=1,offset=off)[0]); off+=4
        frames.append(np.frombuffer(data,dtype=REC_DT,count=n,offset=off))
        off+=n*24
    return frames

def points_in_noise(frames, f, xs, ys, radius=0.0):
    """Return bool arrays (n,2): inside union of enabled records, inside XOR-active area."""
    rec = frames[f]
    xs = np.asarray(xs,float); ys=np.asarray(ys,float)
    union = np.zeros(len(xs),bool); xor = np.zeros(len(xs),bool)
    if len(rec)==0:
        return union, xor
    cx = GAME_W/2 + rec['x'].astype(float)
    cy = GAME_H/2 - rec['y'].astype(float)
    th = np.radians(rec['rot'].astype(float)); co=np.cos(th); si=np.sin(th)
    hw = rec['w'].astype(float)/2; hh=rec['h'].astype(float)/2
    for i in range(len(xs)):
        dx = xs[i]-cx; dy = ys[i]-cy
        lx = co*dx - si*dy; ly = si*dx + co*dy
        inside = (np.abs(lx) <= hw+radius) & (np.abs(ly) <= hh+radius)
        if inside.any():
            union[i] = True
            # active noise = union of non-subtract blocks xor (toggled by each subtract block)
            nfalse = int(np.count_nonzero(inside & (rec['sub']==0)))
            ntrue  = int(np.count_nonzero(inside & (rec['sub']==1)))
            xor[i] = bool(nfalse) ^ bool(ntrue & 1)
    return union, xor

# ---------- monotone cubic Hermite (PCHIP) interpolation ----------
def _pchip_slopes(x, y):
    n=len(x)
    h=np.diff(x); d=np.diff(y)/h
    m=np.zeros(n)
    if n==2:
        m[:] = d[0]
        return m
    for i in range(1,n-1):
        if d[i-1]*d[i] > 0:
            w1=2*h[i]+h[i-1]; w2=h[i]+2*h[i-1]
            m[i]=(w1+w2)/(w1/d[i-1]+w2/d[i])
    # end points
    def endp(h0,h1,d0,d1):
        z=((2*h0+h1)*d0 - h0*d1)/(h0+h1)
        if z*d0 <= 0: return 0.0
        if d0*d1 <= 0 and abs(z)>3*abs(d0): return 3*d0
        return z
    m[0]=endp(h[0],h[1],d[0],d[1])
    m[-1]=endp(h[-1],h[-2],d[-1],d[-2])
    return m

def pchip(x, y, q):
    x=np.asarray(x,float); y=np.asarray(y,float); q=np.asarray(q,float)
    if len(x)==1: return np.full(q.shape,y[0],float)
    m=_pchip_slopes(x,y)
    idx=np.searchsorted(x,q,side='right')-1
    idx=np.clip(idx,0,len(x)-2)
    h=x[idx+1]-x[idx]; t=(q-x[idx])/h
    t2=t*t; t3=t2*t
    h00=2*t3-3*t2+1; h10=t3-2*t2+t; h01=-2*t3+3*t2; h11=t3-t2
    return h00*y[idx]+h10*h*m[idx]+h01*y[idx+1]+h11*h*m[idx+1]

def smoothstep(u):
    u=np.clip(u,0.0,1.0)
    return u*u*(3.0-2.0*u)

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--choreo',default=str(ROOT/'analysis/choreography_v6.json'))
    ap.add_argument('--targets',default=str(ROOT/'analysis/note_targets.json'))
    ap.add_argument('--overrides',default=str(ROOT/'analysis/choreo_overrides.json'))
    ap.add_argument('--out',default=str(ROOT/'analysis/hand_animation.npz'))
    ap.add_argument('--meta',default=str(ROOT/'analysis/hand_animation_meta.json'))
    ap.add_argument('--palm_source',choices=['anchors','active'],default='active')
    args=ap.parse_args()

    choreo=json.load(open(args.choreo,encoding='utf-8'))
    assignments={int(k):int(v) for k,v in choreo['assignments'].items()}
    overrides=json.load(open(args.overrides,encoding='utf-8-sig')) if Path(args.overrides).exists() else {}
    targets=json.load(open(args.targets,encoding='utf-8'))
    print('assignments',len(assignments),'targets',len(targets))

    # ---- active target tables and note records ----
    active = [[{},{}] for _ in range(NFR)]      # active[f][side][fid] = (x,y,nid)
    contact = np.zeros((NFR,10),bool)
    contact_note = np.full((NFR,10),-1,np.int16)
    segments = {fid:[] for fid in range(10)}   # note records assigned to each finger
    note_records={}
    for n in targets:
        nid=int(n['id']); fid=assignments[nid]
        p=[[int(f),float(x),float(y)] for f,x,y in n['path']]
        if str(nid) in overrides:
            ov=overrides[str(nid)]; px=float(ov[0]); py=float(ov[1])
            typ=int(n['type'])
            if typ==3:
                p=[[f,px,py] for f,_,_ in p]
            else:
                base=next(q for q in p if q[0]==int(n['frame']))
                dx=px-float(base[1]); dy=py-float(base[2])
                p=[[f,x+dx,y+dy] for f,x,y in p]
        final=[[f,float(game_to_final([x,y])[0]),float(game_to_final([x,y])[1])] for f,x,y in p]
        pmap={f:(x,y) for f,x,y in final}
        cs=int(n['contactStart']); ce=int(n['contactEnd'])
        rec=dict(id=nid,type=int(n['type']),frame=int(n['frame']),endFrame=int(n['endFrame']),
                 contactStart=cs,contactEnd=ce,fid=fid,hand=FINGER_SPECS[fid][0],pmap=pmap,
                 game_path=p,final_path=final,below=bool(n['below']))
        segments[fid].append(rec); note_records[nid]=rec
        for f in range(cs,ce+1):
            if f not in pmap:
                raise RuntimeError(f'note {nid} path missing contact frame {f}')
            side=SIDES[FINGER_SPECS[fid][0]]
            if fid in active[f][side]:
                raise RuntimeError(f'finger {fid} has two active notes at frame {f}')
            active[f][side][fid]=(pmap[f][0],pmap[f][1],nid)
            contact[f,fid]=True
            contact_note[f,fid]=nid
    for fid in segments:
        segments[fid].sort(key=lambda r:r['contactStart'])
        for a,b in zip(segments[fid],segments[fid][1:]):
            if b['contactStart']<=a['contactEnd']:
                raise RuntimeError(f'finger {fid} overlap {a["id"]} and {b["id"]}')
    print('contact entries',int(contact.sum()),'notes',len(segments))

    # ---- palm centre curves ----
    fr=np.arange(NFR,dtype=float)
    palm=np.zeros((NFR,2,2),float)
    if args.palm_source=='active':
        # Derive each hand's keyframes from that hand's own demand only.  A
        # shared frame table keyed on "either hand active" pinned an idle hand
        # at its old position until the next event, then teleported it in the
        # last few frames.  Per-hand tables let PCHIP use the whole idle gap.
        last={'L':HOME_C['L'].copy(),'R':HOME_C['R'].copy()}
        for s,side in enumerate(('L','R')):
            at=[0]; vals=[HOME_C[side].copy()]
            for f in range(1,NFR-1):
                d=active[f][s]
                if d:
                    Ts=[(v[0],v[1]) for v in d.values()]; Fs=list(d.keys())
                    C,v,_=solve_palm(Ts,Fs,c_prev=last[side],dpref=0.9,w_prev=0.08,iters=100)
                    last[side]=C
                    at.append(f); vals.append(C)
            at.append(NFR-1); vals.append(HOME_C[side].copy())
            at=np.array(at,float); vals=np.array(vals,float)
            palm[:,s,0]=pchip(at,vals[:,0],fr)
            palm[:,s,1]=pchip(at,vals[:,1],fr)
    else:
        groups=choreo['groups']
        at=np.array([0]+[int(g['frame']) for g in groups]+[NFR-1],float)
        vals=np.zeros((len(at),2,2),float)
        vals[0,0]=HOME_C['L']; vals[0,1]=HOME_C['R']
        vals[-1,0]=HOME_C['L']; vals[-1,1]=HOME_C['R']
        for i,g in enumerate(groups,start=1):
            vals[i,0]=g.get('palmL',HOME_C['L'])
            vals[i,1]=g.get('palmR',HOME_C['R'])
        # de-duplicate identical frame anchors (keep last)
        uniq={}
        for i,t in enumerate(at): uniq[int(t)]=vals[i]
        at=np.array(sorted(uniq),float)
        vals=np.array([uniq[int(t)] for t in at],float)
        for s in range(2):
            palm[:,s,0]=pchip(at,vals[:,s,0],fr)
            palm[:,s,1]=pchip(at,vals[:,s,1],fr)
    raw_palm=palm.copy()

    # iterate: project feasible at active frames, smooth palm curve, project again
    n_iter=14 if args.palm_source=='active' else 4
    for it in range(n_iter):
        for f in range(NFR):
            for s in range(2):
                d=active[f][s]
                if d:
                    Ts=[(v[0],v[1]) for v in d.values()]; Fs=list(d.keys())
                    C,_=project_palm(Ts,Fs,palm[f,s],iters=60)
                    palm[f,s]=C
        if it<n_iter-1:
            new=palm.copy()
            new[1:-1,0]=0.25*palm[:-2,0]+0.5*palm[1:-1,0]+0.25*palm[2:,0]
            new[1:-1,1]=0.25*palm[:-2,1]+0.5*palm[1:-1,1]+0.25*palm[2:,1]
            palm=new
    # final feasibility audit + violation stats
    maxv=0.0; nviol=0
    for f in range(NFR):
        for s in range(2):
            for fid,(tx,ty,nid) in active[f][s].items():
                B=palm[f,s]+np.array(FINGER_SPECS[fid][2],float)
                d=float(np.linalg.norm(np.array([tx,ty])-B)); L=FINGER_SPECS[fid][3]
                v=max(d-0.985*L, MIN_EXT*L-d, 0.0)
                if v>1e-3: nviol+=1
                maxv=max(maxv,v)
    palm_step=np.linalg.norm(np.diff(palm,axis=0),axis=2)
    print('palm max active violation',round(maxv,3),'nviol',nviol,'raw max correction',round(float(np.abs(palm-raw_palm).max()),2),
          'max step',round(float(palm_step.max()),2),'p99 step',round(float(np.percentile(palm_step,99)),2))

    # ---- fingertip trajectories ----
    tips=np.zeros((NFR,10,2),float)
    heights=np.zeros((NFR,10),float)
    active_mask=np.zeros((NFR,10),bool)
    clamp_log=[]
    rest_cache=np.zeros((NFR,10,2),float)
    for f in range(NFR):
        for fid in range(10):
            side=FINGER_SPECS[fid][0]
            rest_cache[f,fid]=rest_tip(fid,palm[f,SIDES[side]])
    def radial_blend(base, A, B, s):
        """Blend two tip targets around the finger base instead of through it."""
        v0 = np.asarray(A, float) - base
        v1 = np.asarray(B, float) - base
        r0 = float(np.linalg.norm(v0))
        r1 = float(np.linalg.norm(v1))
        if r0 < 1e-6 or r1 < 1e-6:
            return (1.0 - s) * np.asarray(A, float) + s * np.asarray(B, float)
        a0 = math.atan2(v0[1], v0[0])
        a1 = math.atan2(v1[1], v1[0])
        da = (a1 - a0 + math.pi) % (2.0 * math.pi) - math.pi
        r = (1.0 - s) * r0 + s * r1
        a = a0 + da * s
        return base + np.array([math.cos(a) * r, math.sin(a) * r])
    for fid in range(10):
        segs=segments[fid]
        # occupancy arrays for quick segment search
        starts=np.array([s['contactStart'] for s in segs]); ends=np.array([s['contactEnd'] for s in segs])
        for f in range(NFR):
            if contact[f,fid]:
                tx,ty,_=active[f][SIDES[FINGER_SPECS[fid][0]]][fid]
                tips[f,fid]=(tx,ty); heights[f,fid]=0.0; active_mask[f,fid]=True
                continue
            # previous / next segments
            pi=np.searchsorted(ends,f,side='left')-1 if len(segs) else -1
            ni=np.searchsorted(starts,f,side='right') if len(segs) else 0
            prev=segs[pi] if pi>=0 else None
            nxt=segs[ni] if ni<len(segs) else None
            rest=rest_cache[f,fid]
            Bbase=palm[f,SIDES[FINGER_SPECS[fid][0]]]+np.array(FINGER_SPECS[fid][2],float)
            if prev is None and nxt is None:
                tip=rest.copy(); h=0.25
            elif prev is None:
                A=rest; B=np.array(nxt['pmap'][nxt['contactStart']],float)
                total=nxt['contactStart']
                # approach during the last min(9,total) frames before contact
                a=min(16,max(1,total//2))
                if f>=nxt['contactStart']-a:
                    u=(f-(nxt['contactStart']-a))/max(1,a)
                    s=smoothstep(u); tip=radial_blend(Bbase,A,B,float(s)); h=0.25+0.5*math.sin(math.pi*u)
                else:
                    tip=A.copy(); h=0.25
                active_mask[f,fid]=True
            elif nxt is None:
                A=np.array(prev['pmap'][prev['contactEnd']],float); B=rest
                total=NFR-prev['contactEnd']
                r=min(14,max(1,total//2))
                if f<=prev['contactEnd']+r:
                    u=(f-prev['contactEnd'])/max(1,r)
                    s=smoothstep(u); tip=radial_blend(Bbase,A,B,float(s)); h=0.25+0.5*math.sin(math.pi*u)
                else:
                    tip=B.copy(); h=0.25
                active_mask[f,fid]=True
            else:
                A=np.array(prev['pmap'][prev['contactEnd']],float)
                B=np.array(nxt['pmap'][nxt['contactStart']],float)
                total=nxt['contactStart']-prev['contactEnd']
                t=f-prev['contactEnd']
                if total<=12:
                    u=t/total; s=smoothstep(u)
                    tip=radial_blend(Bbase,A,B,float(s))
                    h=0.2+0.6*math.sin(math.pi*u)
                else:
                    r=min(12,max(2,total//2-1)); a=min(16,max(2,total//2-1))
                    if t<=r:
                        u=t/r; s=smoothstep(u); tip=radial_blend(Bbase,A,rest,float(s))
                    elif t>=total-a:
                        u=(t-(total-a))/a; s=smoothstep(u); tip=radial_blend(Bbase,rest,B,float(s))
                    else:
                        tip=rest.copy()
                    h=0.25+0.5*math.sin(math.pi*min(1.0,t/total))
                active_mask[f,fid]=True
            # keep the rendered tip within the same reachable radial band as the IK
            v=tip-Bbase; dist=float(np.linalg.norm(v)); L=FINGER_SPECS[fid][3]
            if dist>1e-6:
                d2=min(max(dist,MIN_EXT*L),0.985*L)
                if abs(d2-dist)>0.01:
                    clamp_log.append((f,fid,round(dist-d2,2)))
                    tip=Bbase+v/dist*d2
            tips[f,fid]=tip; heights[f,fid]=h
    # ---- jump statistics ----
    d=np.linalg.norm(np.diff(tips,axis=0),axis=2)
    jumps=[]
    for f in range(1,NFR):
        for fid in range(10):
            if d[f-1,fid]>60:
                jumps.append((int(f),int(fid),round(float(d[f-1,fid]),1),bool(contact[f,fid]),bool(contact[f-1,fid]),int(contact_note[f,fid])))
    jumps.sort(key=lambda z:-z[2])
    print('max tip step',round(float(d.max()),1),'p999',round(float(np.percentile(d,99.9)),1),
          'steps>100',int((d>100).sum()),'clamps',len(clamp_log),
          'maxclamp',max(clamp_log,key=lambda z:z[2]) if clamp_log else None)
    print('worst jumps',jumps[:12])
    # ---- noise overlap diagnostics ----
    noise=load_noise()
    gx=(tips[...,0]-SCREEN_X0)/SCALE; gy=(tips[...,1]-SCREEN_Y0)/SCALE
    noncontact_union=0; noncontact_xor=0; contact_union=0; contact_xor=0
    noncontact_frames=set(); by_type={'1':0,'2':0,'3':0,'4':0}
    for f in range(NFR):
        for fid in range(10):
            u,x=points_in_noise(noise,f,[gx[f,fid]],[gy[f,fid]])
            if contact[f,fid]:
                contact_union += int(u[0]); contact_xor += int(x[0])
                if u[0] or x[0]:
                    by_type[str(int(note_records[int(contact_note[f,fid])]['type']))]+=1
            else:
                if u[0] or x[0]:
                    noncontact_union += int(u[0]); noncontact_xor += int(x[0]); noncontact_frames.add(f)
    print('noise: contact union/xor',contact_union,contact_xor,'by type',by_type,
          '| non-contact union/xor',noncontact_union,noncontact_xor,'frames',len(noncontact_frames))
    # Contact point inside active noise: count notes whose hit point is covered.
    hit_union=hit_xor=0
    for n in targets:
        fid=assignments[int(n['id'])]; f=int(n['frame']); p=note_records[int(n['id'])]['pmap'][f]
        gx0=(p[0]-SCREEN_X0)/SCALE; gy0=(p[1]-SCREEN_Y0)/SCALE
        u,x=points_in_noise(noise,f,[gx0],[gy0]); hit_union+=int(u[0]); hit_xor+=int(x[0])
    print('hit-point noise union/xor',hit_union,hit_xor)

    np.savez_compressed(args.out,palm=palm.astype(np.float32),tips=tips.astype(np.float32),
        heights=heights.astype(np.float32),contact=contact,contact_note=contact_note,active_mask=active_mask)
    meta=dict(n_frames=NFR,fps=FPS,choreo=Path(args.choreo).name,
              max_palm_violation=round(maxv,3),n_active_violations=nviol,
              max_tip_step=round(float(d.max()),2),n_tip_steps_over100=int((d>100).sum()),
              noise=dict(contact_union=contact_union,contact_xor=contact_xor,
                         noncontact_union=noncontact_union,noncontact_xor=noncontact_xor,
                         noncontact_overlap_frames=len(noncontact_frames),contact_types=by_type,
                         hit_union=hit_union,hit_xor=hit_xor),
              worst_jumps=jumps[:30])
    json.dump(meta,open(args.meta,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
    print('wrote',args.out)
if __name__=='__main__':
    main()
