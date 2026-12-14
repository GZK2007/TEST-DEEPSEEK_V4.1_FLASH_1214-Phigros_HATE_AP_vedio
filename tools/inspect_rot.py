import json,collections
ns=json.load(open('analysis/hit_positions.json',encoding='utf-8'))
for n in ns:
    if 85<=n['sec']<=86:
        print({k:n[k] for k in ('sec','line','type','positionX','noteX','noteY','linePose')})
print('uniq linePose keys sample')
for n in ns[:5]: print(n['sec'],n['line'],n['linePose'])
