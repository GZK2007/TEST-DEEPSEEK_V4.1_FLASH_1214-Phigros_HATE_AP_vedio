import urllib.request, re
for f in ['catalog-0z35F1gC.js','chart-overview-DEP2z2NZ.js','song-play-6KbPZF9F.js']:
    u='https://phigros.tools/assets/'+f
    r=urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'})
    d=urllib.request.urlopen(r,timeout=30).read(); open('analysis/'+f,'wb').write(d); print(f,len(d))
    t=d.decode('utf-8','replace')
    for pat in [r'fetch\([^)]*\)', r'["\'`][^"\'`]*(?:/api|\.json|chart|Charts|notes|judge)[^"\'`]*["\'`]']:
        print(pat, re.findall(pat,t,flags=re.I)[:30])
