import urllib.request, re
for f in ['modules-BVi74cKX.js']:
    u='https://phigros.tools/assets/'+f
    r=urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'})
    d=urllib.request.urlopen(r,timeout=30).read(); open('analysis/'+f,'wb').write(d); print(f,len(d))
    t=d.decode('utf-8','replace')
    print(t[:6000])
