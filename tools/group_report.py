import json, collections
notes=json.load(open('analysis/note_targets.json',encoding='utf-8'))
g=collections.defaultdict(list)
for n in notes: g[n['frame']].append(n)
active_by_frame=collections.defaultdict(list)
for n in notes:
    if n['type']==3:
        for p in n['path']:
            active_by_frame[p[0]].append(n)
for f in sorted(g):
    ns=g[f]
    if len(ns)>=3 or len(active_by_frame[f])>=2:
        hold_ids={n['id'] for n in active_by_frame[f]}
        print(f"f={f:4d} t={ns[0]['sec']:7.3f} new={len(ns)} activeHolds={len(hold_ids)} total={len(ns)+len(hold_ids)}", 'new:', [(n['id'],n['type'],round(n['x'],0),round(n['y'],0)) for n in ns], 'holds:',[(n['id'],round(n['x'],0),round(n['y'],0),n['endFrame']) for n in active_by_frame[f]])
