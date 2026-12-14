import json, math, collections, statistics
notes=json.load(open('analysis/hit_positions.json',encoding='utf-8'))
notes.sort(key=lambda n:n['sec'])
xs=[n['noteX'] for n in notes]; ys=[n['noteY'] for n in notes]
print('n',len(notes))
for axis,vals in [('x',xs),('y',ys)]:
    vals=sorted(vals)
    print(axis,'min',round(vals[0],1),'p1',round(vals[int(.01*len(vals))],1),'p5',round(vals[int(.05*len(vals))],1),'p10',round(vals[int(.1*len(vals))],1),'p25',round(vals[int(.25*len(vals))],1),'median',round(statistics.median(vals),1),'p75',round(vals[int(.75*len(vals))],1),'p90',round(vals[int(.9*len(vals))],1),'p95',round(vals[int(.95*len(vals))],1),'p99',round(vals[int(.99*len(vals))],1),'max',round(vals[-1],1))
print('y>900',sum(1 for y in ys if y>900),'y>1000',sum(1 for y in ys if y>1000),'y>1050',sum(1 for y in ys if y>1050),'y<100',sum(1 for y in ys if y<100),'x<150',sum(1 for x in xs if x<150),'x>1290',sum(1 for x in xs if x>1290))
# per frame groups
FPS=30
groups=collections.defaultdict(list)
for n in notes:
    f=round(n['sec']*FPS)
    groups[f].append(n)
maxn=max(len(v) for v in groups.values())
print('max notes/frame',maxn,'frames with >1',sum(1 for v in groups.values() if len(v)>1),'frames with >=6',[(f/30,len(v)) for f,v in sorted(groups.items()) if len(v)>=6][:20])
# per-frame group spread/positions
big=[]
for f,v in sorted(groups.items()):
    if len(v)>=2:
        maxdist=0
        for i in range(len(v)):
            for j in range(i+1,len(v)):
                d=math.hypot(v[i]['noteX']-v[j]['noteX'],v[i]['noteY']-v[j]['noteY'])
                maxdist=max(maxdist,d)
        big.append((maxdist,f,len(v),[(round(n['noteX']),round(n['noteY']),int(n['type'])) for n in v]))
big.sort(reverse=True)
print('largest chord spreads:')
for b in big[:15]: print(round(b[0],1),round(b[1]/30,3),b[2],b[3])
# note deltas min
secs=sorted(set(round(n['sec'],6) for n in notes))
deltas=[round((secs[i+1]-secs[i]),3) for i in range(len(secs)-1)]
print('unique times',len(secs),'min delta',min(deltas),'small deltas',collections.Counter(d for d in deltas if d<=0.02).most_common(10))
# holds
holds=[n for n in notes if n['type']==3]
print('hold count',len(holds),'max holdSec',max(n['holdSec'] for n in holds),'holds overlapping others start?',sum(1 for h in holds if any(o is not h and h['sec']<o['sec']<h['sec']+h['holdSec'] for o in notes)))
# type-specific coordinate ranges
for typ in [1,2,3,4]:
    a=[n for n in notes if n['type']==typ]
    print('type',typ,'count',len(a),'x',round(min(n['noteX'] for n in a)),round(max(n['noteX'] for n in a)),'y',round(min(n['noteY'] for n in a)),round(max(n['noteY'] for n in a)))
# target coordinate if reference at 1920x1440 centered
print('final max coords for ref 1920x1440 @ x=320', 'x', 320+max(xs)*4/3, 'y', max(ys)*4/3)
