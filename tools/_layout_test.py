import sys, numpy as np, itertools
sys.path.insert(0,'tools')
from hand_model import *
TL=game_to_final([108,135]); TR=game_to_final([1332,135]); BL=game_to_final([108,945]); BR=game_to_final([1332,945])
print('corners final',TL,TR,BL,BR)
# Option A: left at TL handles TL+TR at TL (two contacts) + tap, right at BR handles BL+BR at BR
for tx in [780,820,860,900,950,1000]:
    tap=np.array([tx,SCREEN_Y0+SCALE*410])
    for fids in [[0,1,2],[1,2,3],[2,3,4],[0,1,4],[0,2,3],[0,2,4],[1,2,4]]:
        targets=[TL,TL,tap]
        C,v,c=solve_palm(targets,fids,dpref=0.9)
        if v<1:
            print('L x',tx,'fids',fids,'C',np.round(C,1),'viol',round(v,2),'tap',np.round(tap,1))
for fids in [[0,1],[1,2],[5,6],[6,7],[7,8],[8,9],[5,9]]:
    side=FINGER_SPECS[fids[0]][0]
    C,v,c=solve_palm([BR,BR],fids)
    if v<1: print('R',fids,'C',np.round(C,1),'viol',round(v,2))
# Try alternative Option B: left at BL handles TL+BL at BL; right at TR handles TR+BR at TR
for tx in [400,500,600,700,800,900,1000]:
    tap=np.array([tx,SCREEN_Y0+SCALE*410])
    for fids in [[0,1,2],[1,2,3],[2,3,4],[0,1,4],[0,2,3]]:
        C,v,c=solve_palm([BL,BL,tap],fids)
        if v<1: print('B L x',tx,'fids',fids,'C',np.round(C,1),'viol',round(v,2))
