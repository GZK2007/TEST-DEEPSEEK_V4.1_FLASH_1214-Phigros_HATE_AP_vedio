import json
h=json.load(open('analysis/hit_positions.json',encoding='utf-8'))
print(type(h), len(h) if hasattr(h,'__len__') else '')
if isinstance(h,dict): print(h.keys()); 
else: print(h[:2])
