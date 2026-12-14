import json,collections,statistics
ns=json.load(open('analysis/hit_positions.json',encoding='utf-8'))
print('count',len(ns),'types',collections.Counter(n['type'] for n in ns))
holds=[n for n in ns if n['type']==3]
print('holds',len(holds),'max hold',max(n['holdSec'] for n in holds),'min',min(n['holdSec'] for n in holds),'total dur',sum(n['holdSec'] for n in holds))
print('types with holdSec>0',collections.Counter(n['type'] for n in ns if n['holdSec']>0))
print('hold start range',min(h['sec'] for h in holds),max(h['sec'] for h in holds),'end max',max(h['sec']+h['holdSec'] for h in holds))
print('flicks',sum(n['type']==4 for n in ns),'drags',sum(n['type']==2 for n in ns))
# frame gaps / min contact need
by=collections.defaultdict(list)
for n in ns: by[round(n['sec']*30)].append(n)
print('frames with hits',len(by),'max notes/frame',max(map(len,by.values())))
# simultaneous notes and holds per frame, count active holds
frames=sorted(by)
maxhold=0; maxnotes=0; maxact=0
for f,g in by.items():
    act=[h for h in holds if round(h['sec']*30)<=f<=round((h['sec']+h['holdSec'])*30)]
    maxact=max(maxact,len(act))
print('max concurrent active holds',maxact)
# are there frames with no finger capacity? holds+simultaneous taps
worst=[]
for f in frames:
    act=[h for h in holds if round(h['sec']*30)<=f<round((h['sec']+h['holdSec'])*30)+1]
    taps=[n for n in by[f] if n['type']!=3 or round(n['sec']*30)!=f]
    need=len(act)+len(by[f]); # rough
    worst.append((need,f,len(by[f]),len(act)))
print('worst rough notes+holds',sorted(worst,reverse=True)[:10])
