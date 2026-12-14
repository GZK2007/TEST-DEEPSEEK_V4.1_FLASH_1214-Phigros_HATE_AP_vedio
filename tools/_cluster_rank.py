import json, sys, itertools
import numpy as np
sys.path.insert(0,'tools')
from hand_model import FINGER_SPECS, HOME_C, solve_palm, game_to_final
import importlib.util
spec=importlib.util.spec_from_file_location('jc','tools/_joint_cluster.py'); jc=importlib.util.module_from_spec(spec); spec.loader.exec_module(jc)
notes=jc.notes

def inversions(assign,hand,frame):
    an=jc.active_notes(assign,frame,hand)
    items=[]
    for nid in an:
        t=jc.target(nid,frame,0.0)
        # game x easier: find path x
        x=None
        for ff,px,py in notes[nid]['path']:
            if ff==frame: x=px
        items.append((assign[nid],x))
    inv=0
    for i in range(len(items)):
        for j in range(i+1,len(items)):
            fi,xi=items[i]; fj,xj=items[j]
            if fi<fj and xi>xj+2: inv+=1
            if fi>fj and xi<xj-2: inv+=1
    return inv

def eval2(assign,hand):
    r=jc.eval_hand(assign,hand,{})
    inv=0
    for f in r['frames']:
        inv+=inversions(assign,hand,f['f'])
    jumps=[]
    prev=np.array(HOME_C[hand],float)
    for f in r['frames']:
        C=np.array(f['C']); jumps.append(float(np.linalg.norm(C-prev))); prev=C
    return r,inv,max(jumps),jumps

def all_assignments(hand_notes,hand):
    fids=jc.L_F if hand=='L' else jc.R_F
    order=sorted(hand_notes,key=lambda nid:(notes[nid]['contactStart'],nid)); sols=[]
    def rec(i,assign,used):
        if i==len(order):
            r,inv,maxj,jumps=eval2(assign,hand)
            sols.append((r['maxv'],inv,maxj,r['travel'],dict(assign)))
            return
        nid=order[i]; n=notes[nid]; s=n['contactStart']; e=n['contactEnd']
        for fid in fids:
            ok=True
            for pn in used.get(fid,[]):
                if not (e<notes[pn]['contactStart'] or s>notes[pn]['contactEnd']): ok=False; break
            if not ok: continue
            assign[nid]=fid; used.setdefault(fid,[]).append(nid)
            rec(i+1,assign,used)
            used[fid].pop()
            if not used[fid]: del used[fid]
            del assign[nid]
    rec(0,{}, {})
    return sols

for label,hand,ids in [('L_centerL','L',[807,808,809,810,813,814]),('R_centerL','R',[811,812,815,816])]:
    sols=all_assignments(ids,hand)
    print('===',label,'total',len(sols))
    # filter vmax<=1.1
    filt=[s for s in sols if s[0]<=1.1]
    print('vmax<=1.1',len(filt))
    print('-- by inversions then maxjump/travel')
    for s in sorted(filt,key=lambda x:(x[1],x[2],x[3]))[:12]:
        print('vmax',round(s[0],3),'inv',s[1],'maxjump',round(s[2],1),'travel',round(s[3],1),'assign',s[4])
    print('-- by travel')
    for s in sorted(filt,key=lambda x:(x[3],x[1]))[:12]:
        print('vmax',round(s[0],3),'inv',s[1],'maxjump',round(s[2],1),'travel',round(s[3],1),'assign',s[4])
