import urllib.request, os, re, json
base='https://phigros.tools'
files=['/assets/charts._id_.play._level-HfHqOAL8.js','/assets/render-DzoN0_L_.js','/assets/primitives-m3qffaZy.js','/assets/stage-rjoKM0Mp.js']
for f in files:
    try:
        r=urllib.request.Request(base+f, headers={'User-Agent':'Mozilla/5.0'})
        d=urllib.request.urlopen(r,timeout=30).read()
        out='analysis/'+os.path.basename(f.split('?')[0]); open(out,'wb').write(d)
        print(f, len(d))
    except Exception as e: print('FAIL',f,repr(e))
# inspect embedded loader data in chart page
t=open('analysis/chart_page.html',encoding='utf-8',errors='replace').read()
for kw in ['loaderData','__TURBO','chart','streamController','enqueue']:
    print(kw, t.find(kw))
# print scripts src and inline script starts
for m in re.finditer(r'<script[^>]*>(.*?)</script>', t, re.S):
    s=m.group(1).strip()
    if s: print('SCRIPT',len(s),s[:300].replace('\n',' '))
