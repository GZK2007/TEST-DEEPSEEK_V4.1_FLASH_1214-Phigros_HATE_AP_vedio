import json
ns=json.load(open('analysis/hit_positions.json',encoding='utf-8'))
print(ns[0]); print(ns[1]);
print('keys',sorted(ns[0].keys()))
# lines info from chart_dump
cd=json.load(open('analysis/chart_dump.json',encoding='utf-8'))
print('top keys',cd.keys())
print('lines',len(cd.get('lines',[])))
print('line0 keys',cd['lines'][0].keys())
print('line0 sample',{k:cd['lines'][0][k] for k in list(cd['lines'][0].keys())[:15] if k not in ('notesAbove','notesBelow','moveEvents','rotateEvents','speedEvents')})
print('note sample', [n for n in ns if n['type']==3][0])
# how many notes outside x/y screen etc
print('ys',min(n['noteY'] for n in ns),max(n['noteY'] for n in ns),'xs',min(n['noteX'] for n in ns),max(n['noteX'] for n in ns))
