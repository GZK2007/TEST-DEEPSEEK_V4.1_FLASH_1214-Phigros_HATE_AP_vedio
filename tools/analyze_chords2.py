import json,collections,math
notes=json.load(open('analysis/hit_positions.json',encoding='utf-8'))
for n in notes: n['tx']=596+0.95*n['noteX']; n['ty']=40+0.95*n['noteY']; n['frame']=round(n['sec']*30)
by=collections.defaultdict(list)
for n in notes: by[n['frame']].append(n)
res=[]
for f,g in by.items():
    pts=[]
    for n in g:
        if not any((n['tx']-p[0])**2+(n['ty']-p[1])**2<400 for p in pts): pts.append((n['tx'],n['ty'],n))
    if len(pts)>=3:
        xs=[p[0] for p in pts]
        res.append((max(xs)-min(xs),f,len(g),len(pts),sorted((round(p[0]),round(p[1]),p[2]['type']) for p in pts)))
res.sort(reverse=True)
for r in res[:15]: print(round(r[1]/30,3),'notes',r[2],'distinct',r[3],'span',round(r[0]),r[4])
print('count',len(res))
# 4 note frames
for f,g in by.items():
    if len(g)==4: print('4-frame',round(f/30,3),[(round(n['tx']),round(n['ty']),n['type']) for n in g])
