import json
p='analysis/choreography_v4.json'
d=json.load(open(p,encoding='utf-8'))
print('meta',d['meta'])
for g in d['groups']:
    if 3168<=g['frame']<=3186:
        print(g)
print('assign 795-825:', {k:v for k,v in d['assignments'].items() if 795<=int(k)<=825})
# nearby note details
nt=json.load(open('analysis/note_targets.json',encoding='utf-8'))
for n in nt:
    if 795<=n['id']<=825:
        print(n['id'],'type',n['type'],'frame',n['frame'],'cs',n['contactStart'],'ce',n['contactEnd'],'path0',n['path'][0][:3],'path_end',n['path'][-1][:3],'line',n.get('line'),'shift',n.get('shift'))
