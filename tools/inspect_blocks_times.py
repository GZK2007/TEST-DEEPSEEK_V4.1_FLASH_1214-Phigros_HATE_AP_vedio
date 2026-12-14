import json
p=json.load(open('analysis/block_poses_sample.json'))
for t in ['6','20','60','160','165','167']:
 print('---',t)
 for b in sorted(p[t],key=lambda b:-b['w']*b['h'])[:20]:
    print(b['i'],'sub' if b['sub'] else '   ','en' if b['en'] else '  ', 'x%.0f y%.0f w%.0f h%.0f rot%.0f'%(b['x'],b['y'],b['w'],b['h'],b['rot']))
