import json,collections,statistics
b=json.load(open('analysis/block_areas.json',encoding='utf-8'))['blockAreaList']
print('blocks',len(b))
# fields
print('keys',collections.Counter(tuple(sorted(x.keys())) for x in b).most_common(5))
# active counts at times
for t in [0,2,6,12,20,30,60,100,140,150,155,160,162,164,165,166,167,168,169,170,171]:
    vis=sum(1 for x in b if x['appearTime']<=t<x['disappearTime'])
    en=sum(1 for x in b if x['enableTime']<=t<x['disableTime'])
    sub=sum(1 for x in b if x['isSubtract'] and x['appearTime']<=t<x['disappearTime'])
    print('t',t,'visible',vis,'enabled',en,'subtract visible',sub)
# time ranges
print('appear min max', min(x['appearTime'] for x in b), max(x['appearTime'] for x in b))
print('disappear min max', min(x['disappearTime'] for x in b), max(x['disappearTime'] for x in b))
# duration stats
dur=[x['disappearTime']-x['appearTime'] for x in b]
print('visible duration median',statistics.median(dur),'max',max(dur),'min',min(dur))
# sample around t=20
ats=[]
for i,x in enumerate(b):
    if x['appearTime']<=20<x['disappearTime']:
        ats.append((i,{k:x[k] for k in ['appearTime','enableTime','disableTime','disappearTime','isSubtract','topRightPercentage','bottomLeftPercentage']}))
print('blocks visible at 20 count',len(ats))
for a in ats[:15]: print(a)
# top-level keys
print('keys of block',list(b[0].keys()))
# size stats from topRight-bottomLeft
ws=[abs(x['topRightPercentage']['x']-x['bottomLeftPercentage']['x']) for x in b]
hs=[abs(x['topRightPercentage']['y']-x['bottomLeftPercentage']['y']) for x in b]
print('width frac',min(ws),statistics.median(ws),max(ws),'height frac',min(hs),statistics.median(hs),max(hs))
print('isSubtract',collections.Counter(x['isSubtract'] for x in b))
