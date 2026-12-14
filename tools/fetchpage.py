import urllib.request, re
url='https://phigros.tools/zh/charts/%E3%83%8F%E3%83%86.rNFrums'
r=urllib.request.Request(url, headers={'User-Agent':'Mozilla/5.0'})
data=urllib.request.urlopen(r,timeout=30).read()
open(r'analysis\chart_page.html','wb').write(data)
t=data.decode('utf-8','replace')
print('len',len(t))
print('\n'.join(sorted(set(re.findall(r'(?:src|href)="([^"]+)"',t)))[:80]))
