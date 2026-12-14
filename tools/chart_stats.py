import json,collections,statistics
d=json.load(open('analysis/chart_dump.json',encoding='utf-8'))
notes=d['notes']
BPM=220.5; TPB=32; TPS=BPM*TPB/60
def sec(tick): return tick/TPS
notes.sort(key=lambda n:(n['time'],n['line'],n['positionX']))
for n in notes:
    n['timeSec']=n['time']/TPS; n['holdSec']=n['holdTime']/TPS; n['endSec']=(n['time']+n['holdTime'])/TPS
print('first 12 sec',[(round(n['timeSec'],3),int(n['type']),round(n['holdSec'],3),round(n['positionX'],2),n['line'],n['below']) for n in notes[:12]])
print('last 12 sec',[(round(n['timeSec'],3),int(n['type']),round(n['holdSec'],3),round(n['positionX'],2),n['line']) for n in notes[-12:]])
print('max end',max(n['endSec'] for n in notes),'video duration',175.0)
print('counts by type',collections.Counter(int(n['type']) for n in notes))
print('counts by second type',collections.Counter(round(n['timeSec'],2) for n in notes if n['timeSec']<10))
# note density per 10 sec
arr=[0]*18
for n in notes:
    arr[int(n['timeSec']//10)]+=1
print('per 10s',arr)
# holds start/end
holds=[n for n in notes if n['type']==3]
print('holds count',len(holds),'first holds',[(round(n['timeSec'],2),round(n['holdSec'],2),n['line']) for n in holds[:5]],'last hold end',max(n['endSec'] for n in holds))
print('items with hold>0 by type',collections.Counter((int(n['type']), n['holdTime']>0) for n in notes))
# simultaneous groups
by={}
for n in notes: by.setdefault(round(n['time'],3),[]).append(n)
multi=[(t/32*60/BPM,len(v),[int(x['type']) for x in v]) for t,v in by.items() if len(v)>1]
print('simultaneous groups',len(multi),'max chord',max(len(v) for v in by.values()),'first multi',multi[:10])
# sort types
for typ in (1,2,3,4):
    ts=[n['timeSec'] for n in notes if n['type']==typ]
    print('type',typ,'count',len(ts),'min',min(ts),'max',max(ts),'median',statistics.median(ts))
json.dump(notes,open('analysis/notes_sec.json','w',encoding='utf-8'),ensure_ascii=False)
