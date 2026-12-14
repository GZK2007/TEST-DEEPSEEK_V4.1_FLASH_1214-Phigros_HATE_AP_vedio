import json,collections,math,statistics
ns=json.load(open('analysis/hit_positions.json',encoding='utf-8'))
# periodic summary per 5s
for a in range(0,175,5):
    g=[n for n in ns if a<=n['sec']<a+5]
    if not g: continue
    fs=collections.defaultdict(list)
    for n in g: fs[round(n['sec']*30)].append(n)
    maxsim=max(map(len,fs.values())); xs=[n['noteX'] for n in g]; ys=[n['noteY'] for n in g]
    rots=[n['linePose']['rot'] for n in g]
    types=collections.Counter(n['type'] for n in g)
    holds=[n for n in g if n['type']==3]
    print(f'{a:3d}-{a+5:3d}s notes={len(g):3d} frames={len(fs):3d} maxsim={maxsim} x[{min(xs):.0f},{max(xs):.0f}] y[{min(ys):.0f},{max(ys):.0f}] rot_med={statistics.median(rots):.0f} types={dict(types)} holds={len(holds)}')
print('rot hist',collections.Counter(round(n['linePose']['rot']/15)*15 for n in ns).most_common(20))
