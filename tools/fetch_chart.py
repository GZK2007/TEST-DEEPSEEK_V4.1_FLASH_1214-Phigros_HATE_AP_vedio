import urllib.request, re
url='https://phigros.tools/chart-data/%E3%83%8F%E3%83%86.rNFrums/AT.phc?v=34rp3pf8aj01g'
r=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0','Referer':'https://phigros.tools/'})
try:
    d=urllib.request.urlopen(r,timeout=30).read(); open('analysis/hate_AT.phc','wb').write(d); print('OK',len(d),d[:40])
except Exception as e: print('FAIL',repr(e))
u='https://phigros.tools/assets/coo-DagoS_SB.js'
d=urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=30).read(); open('analysis/coo-DagoS_SB.js','wb').write(d); print('coo',len(d))
t=d.decode('utf-8','replace')
for kw in ['function','.phc','phc']:
    print(kw, t.count(kw))
print(t[:2000])
