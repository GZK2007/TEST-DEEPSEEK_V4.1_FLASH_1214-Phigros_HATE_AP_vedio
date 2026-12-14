import json, itertools, math, sys, json
from pathlib import Path
import numpy as np
sys.path.insert(0,'tools')
from hand_model import FINGER_SPECS, HOME_C, solve_palm, game_to_final

notes={n['id']:n for n in json.load(open('analysis/note_targets.json',encoding='utf-8'))}
L_F=[0,1,2,3,4]; R_F=[5,6,7,8,9]
DEF_FRAMES=list(range(3175,3182))
def target(nid,f,dy=0.0):
    n=notes[nid]; 
    for ff,x,y in n['path']:
        if ff==f:
            X,Y=game_to_final([x,y]); return (float(X),float(Y+0.88*dy))
    return None
def active_notes(assign, f, hand):
    out=[]
    for nid,fid in assign.items():
        n=notes[nid]
        if FINGER_SPECS[fid][0]==hand and n['contactStart']<=f<=n['contactEnd']:
            out.append(nid)
    return out
def eval_hand(assign, hand, dys, startC=None):
    fids=[]; Cprev=np.array(startC if startC is not None else HOME_C[hand],float)
    frames=[]; vsum=0.0; vmax=0.0; travel=0.0; curls=0.0
    # active frames union
    fs=sorted({f for nid in assign for f in range(notes[nid]['contactStart'],notes[nid]['contactEnd']+1)})
    prevC=Cprev.copy()
    for f in fs:
        an=active_notes(assign,f,hand)
        T=[]; F=[]
        for nid in an:
            T.append(target(nid,f,dys.get(nid,0.0))); F.append(assign[nid])
        if not F:
            continue
        C,v,c=solve_palm(T,F,c_prev=prevC,dpref=0.90,w_prev=0.08,iters=80)
        travel+=float(np.linalg.norm(C-prevC))
        vsum+=v; vmax=max(vmax,v)
        # curl residual relative to rest extension 0.82
        for fid,t in zip(F,T):
            B=np.asarray(C)+np.asarray(FINGER_SPECS[fid][2])
            d=np.linalg.norm(np.asarray(t)-B)/FINGER_SPECS[fid][3]
            curls+=abs(d-0.90)
        frames.append(dict(f=f,C=[round(float(C[0]),2),round(float(C[1]),2)],v=round(v,3),targets=[[int(fid),round(float(t[0]),1),round(float(t[1]),1)] for fid,t in zip(F,T)]))
        prevC=C
    return dict(maxv=vmax,sumv=vsum,travel=travel,curls=curls,frames=frames)

def enum_assign(hand_notes, hand, dys, option_mode, topk=20):
    fids=L_F if hand=='L' else R_F
    # recursive assign by start ascending
    order=sorted(hand_notes, key=lambda nid:(notes[nid]['contactStart'],nid))
    all_assign=[]; solutions=[]
    def rec(i, assign, used_by):
        if i==len(order):
            # evaluate
            r=eval_hand(assign,hand,dys)
            solutions.append((r['maxv'],r['travel'],r['sumv'],r['curls'],dict(assign),r))
            return
        nid=order[i]; n=notes[nid]; s=n['contactStart']; e=n['contactEnd']
        for fid in fids:
            ok=True
            for prev_nid in used_by.get(fid,[]):
                pn=notes[prev_nid]
                if not (e<pn['contactStart'] or s>pn['contactEnd']): ok=False; break
            if not ok: continue
            assign[nid]=fid; used_by.setdefault(fid,[]).append(nid)
            rec(i+1,assign,used_by)
            used_by[fid].pop()
            if not used_by[fid]: del used_by[fid]
            del assign[nid]
    rec(0,{}, {})
    solutions.sort(key=lambda x:(x[0]>2.0, x[0], x[1]))
    return solutions[:topk]

if __name__=='__main__':
    import argparse
    ap=argparse.ArgumentParser(); ap.add_argument('--dys',default=''); ap.add_argument('--topk',type=int,default=10); ap.add_argument('--mode',default='all')
    a=ap.parse_args()
    dys={int(k):float(v) for k,v in (x.split(':') for x in a.dys.split(',') if x)}
    modes={
      'bothL':{'L':[807,808,809,810,813,814],'R':[811,812,815,816]},
      'splitLR':{'L':[807,809,810,813,814],'R':[808,811,812,815,816]},
      'splitRL':{'L':[808,809,810,813,814],'R':[807,811,812,815,816]},
      'bothR':{'L':[809,810,813,814],'R':[807,808,811,812,815,816]},
    }
    for mode,hands in modes.items():
        if a.mode!='all' and mode!=a.mode: continue
        print('===== MODE',mode,'=====')
        for hand,ids in hands.items():
            sols=enum_assign(ids,hand,dys,mode,topk=a.topk)
            print('--hand',hand,'notes',ids,'sols',len(sols))
            for s in sols[:a.topk]:
                print('vmax',round(s[0],3),'travel',round(s[1],1),'sumv',round(s[2],2),'curls',round(s[3],2),'assign',s[4])
                for fr in s[5]['frames']:
                    if s[5]['maxv']<=2.0: print('   ',fr['f'],'C',fr['C'],'v',fr['v'],'T',[t[0] for t in fr['targets']])
