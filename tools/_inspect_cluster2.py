import json,collections
nt=json.load(open('analysis/note_targets.json',encoding='utf-8'))
d=json.load(open('analysis/choreography_v4.json',encoding='utf-8'))
for g in d['groups']:
    if 3155<=g['frame']<=3176: print(g)
# prior active notes near 3175 and next after 3181
for n in nt:
    if 3165<=n['contactStart']<=3185 or (n['contactStart']<3175<=n['contactEnd']):
        print('T',n['id'],'type',n['type'],'fr',n['frame'],'cs',n['contactStart'],'ce',n['contactEnd'],'path',n['path'])
