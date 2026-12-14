import json, math, itertools, sys, time, collections
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).parent))
from hand_model import (FINGER_SPECS, HOME_C, rest_tip, solve_palm, game_to_final, SCALE, SCREEN_X0, SCREEN_Y0, CANVAS_W, CANVAS_H)

ROOT=Path(__file__).resolve().parent.parent
NFR=5250
LEFT=[0,1,2,3,4]; RIGHT=[5,6,7,8,9]
def load_targets():
    data=json.load(open(ROOT/'analysis/note_targets.json',encoding='utf-8'))
    return data

def path_of(n):
    return [[int(f),float(x),float(y)] for f,x,y in n['path']]

def build_note_records(overrides=None):
    data=load_targets()
    notes=[]
    for n in data:
        nid=n['id']; typ=n['type']; cs=n['contactStart']; ce=n['contactEnd']
        p=path_of(n)
        if overrides and str(nid) in overrides:
            ov=overrides[str(nid)]
            px,py=float(ov[0]),float(ov[1])
            if typ==3:
                # holds may be folded onto an equivalent point/corridor
                p=[[f,px,py] for f,_,_ in p]
            else:
                # taps/drags/flicks: translate the gesture shape so the hit
                # frame lands on the override while preserving its swipe path
                base=next(q for q in p if q[0]==n['frame'])
                dx=px-float(base[1]); dy=py-float(base[2])
                p=[[f,float(x)+dx,float(y)+dy] for f,x,y in p]
        final=[[f,float(game_to_final([x,y])[0]),float(game_to_final([x,y])[1])] for f,x,y in p]
        pmap={f:(x,y) for f,x,y in final}
        notes.append(dict(id=nid,type=typ,frame=n['frame'],endFrame=n['endFrame'],contactStart=cs,contactEnd=ce,
                          game_path=p,final_path=final,path_map=pmap,hold=(typ==3),below=n['below'],
                          x=final[0][1],y=final[0][2],dur=ce-cs+1, shift=n['shift']))
    return notes

def main():
    import argparse
    ap=argparse.ArgumentParser()
    ap.add_argument('--overrides',default=None)
    ap.add_argument('--finger_overrides',default=None)
    ap.add_argument('--out',default=str(ROOT/'analysis/choreography.json'))
    ap.add_argument('--tol',type=float,default=2.0)
    ap.add_argument('--max-report',type=int,default=25)
    ap.add_argument('--hand_rules',default=None,
                    help='JSON with force_hand {note_id: L/R} and block {L/R:[[first,last],...]}')
    args=ap.parse_args()
    overrides=json.load(open(args.overrides,encoding='utf-8-sig')) if args.overrides else None
    finger_overrides={int(k):int(v) for k,v in json.load(open(args.finger_overrides,encoding='utf-8-sig')).items()} if args.finger_overrides else {}
    hand_rules=json.load(open(args.hand_rules,encoding='utf-8-sig')) if args.hand_rules else {}
    force_hand={int(k):v for k,v in hand_rules.get('force_hand',{}).items()}
    block_hand={s:[(int(a),int(b)) for a,b in hand_rules.get('block',{}).get(s,[])] for s in 'LR'}
    def note_allowed(side,note):
        if note['id'] in force_hand:
            return force_hand[note['id']]==side
        for a,b in block_hand[side]:
            if not (note['contactEnd']<a or note['contactStart']>b):
                return False
        return True
    notes=build_note_records(overrides)
    notes_by_id={n['id']:n for n in notes}
    # group by contactStart
    groups=collections.defaultdict(list)
    for n in notes: groups[n['contactStart']].append(n)
    # occupancy intervals per finger
    occ={fid:[] for fid in range(10)}
    def interval_free(fid,s,e):
        for a,b,nid in occ[fid]:
            if not (e<a or s>b): return False
        return True
    def move_free(fid,note):
        """Reject a finger assignment that would need an impossible transit."""
        p0=note['final_path'][0]
        for a,b,nid in occ[fid]:
            old=notes_by_id[nid]
            pe=old['final_path'][-1]
            if note['contactStart']>b:
                gap=note['contactStart']-b
                dist=math.hypot(p0[1]-pe[1],p0[2]-pe[2])
                if dist>20.0+60.0*gap: return False
            elif note['contactEnd']<a:
                ps=note['final_path'][-1]
                gap=a-note['contactEnd']
                dist=math.hypot(ps[1]-pe[1],ps[2]-pe[2])
                if dist>20.0+60.0*gap: return False
        return True
    sched=[{} for _ in range(NFR)]  # fid -> (x,y,nid)
    assignments={}
    palm_prev={s:np.array(HOME_C[s],float) for s in 'LR'}
    finger_ref={fid:rest_tip(fid,HOME_C[FINGER_SPECS[fid][0]]).copy() for fid in range(10)}
    finger_last_end={fid:-10**9 for fid in range(10)}
    failures=[]; group_log=[]; maxviol=0.0
    def active_targets(side,f):
        order=LEFT if side=='L' else RIGHT
        Ts=[]; Fs=[]
        for fid in order:
            if fid in sched[f]:
                x,y,nid=sched[f][fid]; Ts.append((x,y)); Fs.append(fid)
        return Ts,Fs
    def hand_candidates(side,new_fs):
        # new_fs is a list of note records assigned to this side, sorted by x.
        # A forced finger override may be non-monotonic, so build the finger
        # list positionally; unforced notes get the remaining fingers in order.
        order=LEFT if side=='L' else RIGHT
        m=len(new_fs)
        if m==0:
            yield [], []
            return
        fixed={}
        for i,n in enumerate(new_fs):
            fid=finger_overrides.get(n['id'])
            if fid is not None:
                if FINGER_SPECS[fid][0]!=side:
                    return
                if not interval_free(fid,n['contactStart'],n['contactEnd']):
                    return
                fixed[i]=fid
        used=set(fixed.values())
        free_positions=[i for i in range(m) if i not in fixed]
        free_notes=[new_fs[i] for i in free_positions]
        free_pool=[fid for fid in order if fid not in used]
        if len(free_pool)<len(free_positions):
            return
        for combo in itertools.combinations(free_pool,len(free_positions)):
            ok=True
            for fid,n in zip(combo,free_notes):
                if not interval_free(fid,n['contactStart'],n['contactEnd']):
                    ok=False; break
                if not move_free(fid,n):
                    ok=False; break
            if not ok: continue
            fids=[None]*m
            for i,fid in fixed.items(): fids[i]=fid
            for pos,fid in zip(free_positions,combo): fids[pos]=fid
            yield fids, [n['x'] for n in new_fs]
    def solve_state(f, side, Ts_new, Fs_new, c_prev):
        Ta,Fa=active_targets(side,f)
        T=Ta+list(Ts_new); F=Fa+list(Fs_new)
        if not F:
            # Relax an idle hand toward its home position. This gives the
            # renderer a sensible starting point after long rests.
            c=np.asarray(c_prev,float)
            c=c+0.10*(np.asarray(HOME_C[side],float)-c)
            return c,0.0,0.0,T,F
        C,v,c=solve_palm(T,F,c_prev=np.asarray(c_prev,float),dpref=0.9,w_prev=0.08,iters=80)
        return C,float(v),float(c),T,F
    t0=time.time()
    for gi,f in enumerate(sorted(groups)):
        gnotes=sorted(groups[f],key=lambda n:(n['x'],n['y'],n['id']))
        n=len(gnotes)
        best_feas=None; best_any=None
        for mask in range(1<<n):
            lnotes=sorted([gnotes[i] for i in range(n) if (mask>>i)&1],
                          key=lambda z:(z['x'],z['y'],z['id']))
            rnotes=sorted([gnotes[i] for i in range(n) if not ((mask>>i)&1)],
                          key=lambda z:(z['x'],z['y'],z['id']))
            if not all(note_allowed('L',z) for z in lnotes): continue
            if not all(note_allowed('R',z) for z in rnotes): continue
            # precompute reachable hand candidates
            lc=list(hand_candidates('L',lnotes)); rc=list(hand_candidates('R',rnotes))
            if not lc or not rc: continue
            for lfids,_ in lc:
                for rfids,_ in rc:
                    # movement cost
                    move=0.0; holdpen=0.0
                    for fid,note in zip(lfids,lnotes):
                        move += float(np.linalg.norm(np.array([note['x'],note['y']])-finger_ref[fid]))
                        if note['hold']: holdpen += max(0,note['dur']-2)*4.0
                    for fid,note in zip(rfids,rnotes):
                        move += float(np.linalg.norm(np.array([note['x'],note['y']])-finger_ref[fid]))
                        if note['hold']: holdpen += max(0,note['dur']-2)*4.0
                    # active new targets/fids per hand
                    TsL=[(x['x'],x['y']) for x in lnotes]; TsR=[(x['x'],x['y']) for x in rnotes]
                    CL,vL,cL,TL,FL=solve_state(f,'L',TsL,lfids,palm_prev['L'])
                    CR,vR,cR,TR,FR=solve_state(f,'R',TsR,rfids,palm_prev['R'])
                    cost = move + holdpen + 2.0*(cL+cR) + 20.0*(vL+vR)
                    maxv=max(vL,vR)
                    cand=(cost, maxv, lnotes, rnotes, lfids, rfids,
                          CL,CR,vL,vR,TL,FL,TR,FR)
                    if maxv<=args.tol:
                        if best_feas is None or cost<best_feas[0]:
                            best_feas=cand
                    elif best_feas is None:
                        if best_any is None or (maxv,cost)<(best_any[1],best_any[0]):
                            best_any=cand
        best=best_feas if best_feas is not None else best_any
        if best is None:
            # fallback: assign all gnotes to closest hand (will overlap? should not happen because 10 fingers & intervals maybe)
            failures.append(dict(frame=f,reason='no candidate',notes=[(x['id'],x['type'],round(x['x'],1),round(x['y'],1),x['dur']) for x in gnotes]))
            continue
        (cost,maxv,lnotes,rnotes,lfids,rfids,CL,CR,vL,vR,TL,FL,TR,FR)=best
        # commit
        for fid,note in zip(lfids,lnotes):
            assignments[note['id']]=fid
            occ[fid].append((note['contactStart'],note['contactEnd'],note['id']))
            for pf,x,y in note['final_path']:
                if fid in sched[pf]:
                    print('COLLISION',fid,pf,note['id'],sched[pf][fid]); sys.exit(1)
                sched[pf][fid]=(x,y,note['id'])
            finger_ref[fid]=np.array([note['final_path'][-1][1],note['final_path'][-1][2]],float)
            finger_last_end[fid]=max(finger_last_end[fid],note['contactEnd'])
        for fid,note in zip(rfids,rnotes):
            assignments[note['id']]=fid
            occ[fid].append((note['contactStart'],note['contactEnd'],note['id']))
            for pf,x,y in note['final_path']:
                if fid in sched[pf]:
                    print('COLLISION',fid,pf,note['id'],sched[pf][fid]); sys.exit(1)
                sched[pf][fid]=(x,y,note['id'])
            finger_ref[fid]=np.array([note['final_path'][-1][1],note['final_path'][-1][2]],float)
            finger_last_end[fid]=max(finger_last_end[fid],note['contactEnd'])
        palm_prev['L']=CL; palm_prev['R']=CR
        maxviol=max(maxviol,vL,vR)
        if vL>0.5 or vR>0.5:
            failures.append(dict(frame=f,kind='slack',vL=round(vL,2),vR=round(vR,2),notes=[(x['id'],x['type']) for x in gnotes],lfids=lfids,rfids=rfids))
        group_log.append(dict(frame=f,n=n,vL=round(vL,3),vR=round(vR,3),lfids=lfids,rfids=rfids,cost=round(cost,1),palmL=[round(float(CL[0]),1),round(float(CL[1]),1)],palmR=[round(float(CR[0]),1),round(float(CR[1]),1)]))
        if gi%100==0: print('group',gi,'/',len(groups),'frame',f,'elapsed',round(time.time()-t0,2),flush=True)
    # summary
    counts=collections.Counter(assignments.values())
    print('groups',len(groups),'assigned',len(assignments),'of',len(notes),'maxviol',round(maxviol,2),'failures',len(failures),'time',round(time.time()-t0,2))
    print('finger counts',dict(sorted(counts.items())))
    for fail in failures[:args.max_report]:
        print('FAIL',fail)
    out=dict(meta=dict(generated=time.strftime('%Y-%m-%d %H:%M:%S'),n_notes=len(notes),n_groups=len(groups),n_assigned=len(assignments),max_palm_violation=round(maxviol,3),n_failures=len(failures),finger_overrides={str(k):v for k,v in finger_overrides.items()},argv=sys.argv),assignments={str(k):v for k,v in assignments.items()},finger_counts={str(k):v for k,v in sorted(counts.items())},failures=failures,groups=group_log,
             hand_specs={str(k):dict(hand=v[0],name=v[1],off=list(v[2]),length=v[3],radius=v[4]) for k,v in FINGER_SPECS.items()})
    json.dump(out,open(args.out,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
    print('wrote',args.out)
if __name__=='__main__': main()
