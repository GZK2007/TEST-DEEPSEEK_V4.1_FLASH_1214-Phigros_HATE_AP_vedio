import re
s=open('analysis/coo-DagoS_SB.js',encoding='utf-8').read()
for pat in ['coo_block_new','coo_block_pose','coo_block_']:
    idx=[m.start() for m in re.finditer(pat,s)]
    print(pat, idx[:10])
    for i in idx[:3]: print('---',s[max(0,i-500):i+700].replace(';',';\n')[:1200])
