import urllib.request
u='https://phigros.tools/assets/coo-CvvOJIdc.wasm'
d=urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=30).read()
open('analysis/coo.wasm','wb').write(d); print('wasm',len(d))
