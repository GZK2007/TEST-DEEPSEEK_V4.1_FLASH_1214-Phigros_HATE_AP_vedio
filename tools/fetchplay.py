import urllib.request, re, os
url='https://phigros.tools/zh/charts/%E3%83%8F%E3%83%86.rNFrums/play/AT'
r=urllib.request.Request(url, headers={'User-Agent':'Mozilla/5.0'})
d=urllib.request.urlopen(r,timeout=30).read()
open('analysis/play_page.html','wb').write(d)
t=d.decode('utf-8','replace')
print('len',len(t),'chart count',t.count('chart'))
for m in re.finditer(r'<script[^>]*>(.*?)</script>', t, re.S):
    s=m.group(1).strip()
    if len(s)>500:
        open('analysis/play_router_inline.js','w',encoding='utf-8').write(s)
        print('SCRIPT',len(s)); 
        for kw in ['chart','notes','drag','hold','flick','judgeLine','format']:
            print(kw, [m.start() for m in re.finditer(kw,s)][:5])
print(t[:2000])
