import json
bs=json.load(open('analysis/block_areas.json',encoding='utf-8'))['blockAreaList']
for i in [0,9,100,101,13016,13017,13063,13423,13424,14254,14308]:
    b=bs[i]; print(i,{k:b.get(k) for k in ['appearTime','enableTime','disableTime','disappearTime','isSubtract']},'topR',b.get('topRightPercentage'),'botL',b.get('bottomLeftPercentage'),'rotEvents',len(b.get('rotateEvents',[])))
