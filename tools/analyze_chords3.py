import json,collections,math
notes=json.load(open('analysis/hit_positions.json',encoding='utf-8'))
for n in notes: n['tx']=596+0.95*n['noteX']; n['ty']=40+0.95*n['noteY']; n['frame']=round(n['sec']*30)
by=collections.defaultdict(list)
for n in notes: by[n['frame']].append(n)
mx=(0,None); cnt3=0
for f,g in by.items():
    pts=[]
    for n in g:
        if not any((n['tx']-p[0])**2+(n['ty']-p[1])**2<400 for p in pts): pts.append((n['tx'],n['ty'],n))
    if len(pts)>=3:
        cnt3+=1
        ys=[p[1] for p in pts]; xs=[p[0] for p in pts]
        sp=max(ys)-min(ys)
        if sp>mx[0]: mx=(sp,(f,len(g),sorted((round(p[0]),round(p[1]),p[2]['type']) for p in pts)))
print('3+ distinct frames',cnt3,'max yspan',mx)
# for every frame, minimal max pair yspan if split into 2 groups (pairing)?
# all targets frames max yspan of 2 closest / group into 2 hands; compute min over 2-colorings of max intra-hand yspan and xspan
best_all=[]
for f,g in by.items():
    pts=[]
    for n in g:
        if not any((n['tx']-p[0])**2+(n['ty']-p[1])**2<400 for p in pts): pts.append((n['tx'],n['ty'],n))
    if len(pts)>=2:
        # try all assignments to 2 hands (choose smaller index hand0)
        import itertools
        best=None
        for mask in range(1<<len(pts)):
            groups=[[p for i,p in enumerate(pts) if (mask>>i)&1],[p for i,p in enumerate(pts) if not ((mask>>i)&1)]]
            cost=0
            for grp in groups:
                if len(grp)<=1: continue
                ys=[p[1] for p in grp]; xs=[p[0] for p in grp]
                cost=max(cost, max(ys)-min(ys)+0.4*(max(xs)-min(xs)))
            if best is None or cost<best: best=cost
        best_all.append((best,f,len(pts)))
best_all.sort(reverse=True)
print('worst 2-hand group metric (yspan+0.4*xspan):')
for b in best_all[:10]: print(b[0],round(b[1]/30,3),b[2])
