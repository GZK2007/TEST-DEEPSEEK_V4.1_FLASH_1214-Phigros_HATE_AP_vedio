import json,collections,math
notes=json.load(open('analysis/hit_positions.json',encoding='utf-8'))
for n in notes:
    n['t']=n['sec']; n['tx']=596+0.95*n['noteX']; n['ty']=40+0.95*n['noteY']; n['end']=n['sec']+n.get('holdSec',0) if n['type']==3 else n['sec']
    n['frame']=round(n['sec']*30)
by=collections.defaultdict(list)
for n in notes: by[n['frame']].append(n)
print('target x range',min(n['tx'] for n in notes),max(n['tx'] for n in notes),'y',min(n['ty'] for n in notes),max(n['ty'] for n in notes))
# chords 3+ distinct positions
big=[]
for f,g in by.items():
    pts=[]
    for n in g:
        if not any((n['tx']-p[0])**2+(n['ty']-p[1])**2<400 for p in pts): pts.append((n['tx'],n['ty'],n))
    if len(pts)>=3:
        xs=[p[0] for p in pts]; ys=[p[1] for p in pts]
        big.append((f,len(g),len(pts),max(xs)-min(xs),max(ys)-min(ys),sorted((round(p[0]),round(p[1]),p[2]['type']) for p in pts)))
print('frames with >=3 distinct targets',len(big))
for b in big[:20]: print(round(b[0]/30,3),'notes',b[1],'distinct',b[2],'xspan',round(b[3]),'yspan',round(b[4]),b[5])
# chord max x span, 2 hands; note possible pair-assignment cost e.g. group into <=2 clusters minimize max pair distance
maxspan=max((max(n['tx'] for n in g)-min(n['tx'] for n in g), f, len(g)) for f,g in by.items() if g)
print('max x span any frame',maxspan)
# frames with 2 distinct targets farther than 450
far=[]
for f,g in by.items():
    pts=[]
    for n in g:
        if not any((n['tx']-p[0])**2+(n['ty']-p[1])**2<400 for p in pts): pts.append((n['tx'],n['ty'],n))
    if len(pts)==2:
        d=math.dist(pts[0][:2],pts[1][:2])
        if d>450: far.append((f,d,pts))
print('2-target frames dist>450',len(far)); 
for f,d,pts in far[:30]: print(round(f/30,3),round(d),[(round(p[0]),round(p[1]),p[2]['type']) for p in pts])
# y range of same-frame targets
print('max y span same frame',max((max(p['ty'] for p in g)-min(p['ty'] for p in g),f) for f,g in by.items()))
# counts frames etc
print('frames',len(by),'frames with 4',sum(1 for g in by.values() if len(g)==4),'3',sum(1 for g in by.values() if len(g)==3),'2',sum(1 for g in by.values() if len(g)==2))
# notes during holds count, max simultaneous active holds
maxh=0; tmax=None
for n in notes:
    if n['type']==3:
        t=n['sec']
        cnt=sum(1 for m in notes if m['type']==3 and m['sec']<=t<=m['end'])
        if cnt>maxh: maxh=cnt; tmax=t
print('max simultaneous active holds',maxh,'at',tmax)
