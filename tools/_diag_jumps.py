import numpy as np, json, sys
sys.path.insert(0, 'tools')
from hand_model import FINGER_SPECS

a = np.load('analysis/hand_animation.npz')
tips = a['tips']; contact = a['contact']
ch = json.load(open('analysis/choreography_v8.json'))
ass = {int(k): int(v) for k, v in ch['assignments'].items()}
t = json.load(open('analysis/note_targets.json'))
for fid in range(10):
    segs = sorted([n for n in t if ass[int(n['id'])] == fid], key=lambda n: n['contactStart'])
    print('=== finger', fid, FINGER_SPECS[fid][1], 'n', len(segs))
    for f in range(1, 5250):
        d = float(np.linalg.norm(tips[f, fid] - tips[f - 1, fid]))
        if d > 100:
            prev = next((s for s in reversed(segs) if s['contactEnd'] < f and f - s['contactEnd'] <= 12), None)
            nxt = next((s for s in segs if s['contactStart'] >= f and s['contactStart'] - f <= 12), None)
            p = f"{prev['id']}({prev['contactStart']}-{prev['contactEnd']},x{prev['path'][-1][1]:.0f})" if prev else 'None'
            q = f"{nxt['id']}({nxt['contactStart']}-{nxt['contactEnd']},x{nxt['path'][0][1]:.0f})" if nxt else 'None'
            print(f' f{f:4d} d={d:5.1f} cont={int(contact[f-1,fid])}->{int(contact[f,fid])} prev={p} nxt={q}')
