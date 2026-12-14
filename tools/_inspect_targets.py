import json,collections
d=json.load(open('analysis/note_targets.json',encoding='utf-8'))
for t in [1,2,3,4]:
    ns=[n for n in d if n['type']==t]
    print('type',t,'count',len(ns),'keys',ns[0].keys())
    for n in ns[:2]:
        print({k:n[k] for k in ['id','frame','endFrame','contactStart','contactEnd','path','rot'] if k in n}, 'pathlen',len(n['path']))
