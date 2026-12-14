import json
notes=json.load(open('analysis/note_targets.json',encoding='utf-8'))
for i in [337,347,357,369,817,818,819,820,1396,809,810,811,812]:
    n=notes[i]; print(i,n['type'],round(n['sec'],3),n['frame'],'nom',n['nominalX'],n['nominalY'],'tgt',n['x'],n['y'],'shift',n['shift'],'noSafe',n['noSafe'],'contact',n['contactStart'],n['contactEnd'],'pathlen',len(n['path']))
# count active notes by all contact frames max
from collections import defaultdict
import numpy as np
act=defaultdict(int)
for n in notes:
    for p in n['path']: act[p[0]]+=1
mx=max(act.items(), key=lambda kv: kv[1])
print('max contacts at frame',mx,'time',mx[0]/30)
print('active >10 frames',sum(1 for v in act.values() if v>10),'max',max(act.values()))
# active counts at frame 3363
for f in [3363,3364,1800,1820,2049,3718,3735]:
    print('frame',f,'contacts',act[f])
