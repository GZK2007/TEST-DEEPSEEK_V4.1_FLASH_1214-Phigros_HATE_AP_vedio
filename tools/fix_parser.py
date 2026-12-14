import re
p='tools/parse_phc.py'
s=open(p,encoding='utf-8').read()
s=s.replace("    blocks=json.loads('{'+s[1:extra_len]+'}')\n    extras=json.loads(s[extra_len:]) if len(s)>extra_len else {}", "    dec=json.JSONDecoder(); blocks,endpos=dec.raw_decode('{'+s[1:]); extras={}\n    print('block JSON end char',endpos,'total chars',len(s))")
open(p,'w',encoding='utf-8').write(s)
