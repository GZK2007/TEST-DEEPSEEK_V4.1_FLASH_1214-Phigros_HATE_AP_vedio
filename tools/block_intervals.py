import json
b=json.load(open('analysis/block_areas.json',encoding='utf-8'))['blockAreaList']
print(len(b), b[0])
keys=sorted(set().union(*(x.keys() for x in b)))
print(keys)
for x in b[:3]: print(x)
# durations, active counts
FPS=30; N=5250
ev=[]
for i,x in enumerate(b):
    en0=x.get('enableTime',x.get('appearTime')); en1=x.get('disableTime',x.get('disappearTime'))
    if en0 is None or en1 is None: continue
    f0=max(0,int(en0*FPS)); f1=min(N,int(en1*FPS)+1)
    if f1>f0: ev.append((f0,1,i)); ev.append((f1,-1,i))
ev.sort()
act=set(); idx=0; mx=0; total=0; frames=0; mxframe=0
for f in range(N):
    while idx<len(ev) and ev[idx][0]<=f:
        _,d,i=ev[idx]; idx+=1
        if d==1: act.add(i)
        else: act.discard(i)
    total+=len(act); frames+=1
    if len(act)>mx: mx=len(act); mxframe=f
print('enabled active max',mx,'at',mxframe/FPS,'mean',total/frames,'frames nonzero',sum(1 for f in range(N) if any(True for _ in []) ) if False else '')
# visible active max
ev=[]
for i,x in enumerate(b):
    en0=x['appearTime']; en1=x['disappearTime']
    f0=max(0,int(en0*FPS)); f1=min(N,int(en1*FPS)+1)
    if f1>f0: ev.append((f0,1,i)); ev.append((f1,-1,i))
ev.sort(); act=set(); idx=0; mx=0; total=0
for f in range(N):
    while idx<len(ev) and ev[idx][0]<=f:
        _,d,i=ev[idx]; idx+=1
        if d==1: act.add(i)
        else: act.discard(i)
    total+=len(act)
    if len(act)>mx: mx=len(act); mxframe=f
print('visible active max',mx,'at',mxframe/FPS,'mean',total/N)
print('subtract',sum(bool(x['isSubtract']) for x in b))
# enabled duration total
print('sum enabled dur',sum(max(0,min(x['disableTime'],175)-max(x['enableTime'],0)) for x in b))
