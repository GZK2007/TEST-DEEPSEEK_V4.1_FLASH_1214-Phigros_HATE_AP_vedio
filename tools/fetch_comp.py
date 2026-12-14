import urllib.request, re
u='https://phigros.tools/assets/charts._id_.play._level-Br-tDaWn.js'
r=urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'})
d=urllib.request.urlopen(r,timeout=30).read(); open('analysis/play_component.js','wb').write(d); print(len(d))
t=d.decode('utf-8','replace')
for pat in [r'fetch\([^)]*\)', r'import\([^)]*\)', r'["\'`][^"\'`]*(?:chart|api|json|\.webm|\.png)[^"\'`]*["\'`]']:
    print(pat, re.findall(pat,t,flags=re.I)[:40])
