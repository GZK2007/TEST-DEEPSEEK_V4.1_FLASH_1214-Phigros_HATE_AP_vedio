import json, itertools, numpy as np, sys, time
sys.path.insert(0,'tools')
from hand_model import solve_palm, game_to_final, HOME_C
D={n['id']:n for n in json.load(open('analysis/note_targets.json',encoding='utf-8'))}
def pts(nid,f,dy):
    for fp,x,y in D[nid]['path']:
        if fp==f: return game_to_final([x,y+dy])
    return None
# offsets for left ids 809,810,813,814 and right 811,812,815,816
def search_side(side, ids, allf, old_ids, new_ids, old_frame, mid_frame, end_frame):
    best=[]
    for od in [(4,-4),(8,-8)]: # y delta old pair
        for nd in [(4,-4),(8,-8)]:
            dys={old_ids[0]:od[0],old_ids[1]:od[1],new_ids[0]:nd[0],new_ids[1]:nd[1]}
            for perm in itertools.permutations(allf,len(ids)):
                T0=[pts(nid,old_frame,dys[nid]) for nid in old_ids]
                T1=[pts(nid,mid_frame,dys[nid]) for nid in old_ids]
                T2=[pts(nid,end_frame,dys[nid]) for nid in ids]
                frames=[(T0,list(perm[:2])),(T1,list(perm[:2])),(T2,list(perm))]
                maxv=0.0; Cs=[]
                c=np.array(HOME_C[side],float)
                for T,F in frames:
                    C,v,cst=solve_palm(T,F,c_prev=c,dpref=.9,w_prev=.03,iters=100)
                    maxv=max(maxv,float(v)); Cs.append([round(float(x),1) for x in C]); c=C
                best.append((round(maxv,3),round(float(sum(float(x) for x in Cs[-1])),1),od,nd,perm,Cs))
    best.sort(key=lambda z:z[0])
    return best[:8]
t0=time.time()
print('LEFT 809,810,813,814')
for x in search_side('L',[809,810,813,814],[0,1,2,3,4],[809,810],[813,814],3177,3178,3179): print(x)
print('RIGHT 811,812,815,816')
for x in search_side('R',[811,812,815,816],[5,6,7,8,9],[811,812],[815,816],3177,3178,3179): print(x)
print('time',round(time.time()-t0,2))
