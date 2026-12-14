import json, math
notes=json.load(open('analysis/note_targets.json',encoding='utf-8'))
hp=json.load(open('analysis/hit_positions.json',encoding='utf-8'))
for i in [337,347,357,369,817,1396]:
    n=notes[i]; h=hp[i]
    print(i,'type',n['type'],'line',n['line'],'below',h['below'],'sec',round(n['sec'],3),'pos',n['nominalX'],n['nominalY'],'linePose',h['linePose'],'rotdeg',math.degrees(h['linePose']['rot']))
# line poses for all four holds around 60.8: evaluate from hit_positions linePose is at hit time only; use chart lines? print unique notes line ids
for i in [337,347,357,369,370,371,372,373,374]:
    h=hp[i]; n=notes[i]
    print('note',i,'line',n['line'],'linePose', {k:round(v,3) for k,v in h['linePose'].items()},'target',n['x'],n['y'])
