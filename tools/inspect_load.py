t=open('analysis/song-play-6KbPZF9F.js',encoding='utf-8').read()
for kw in ['function U','E=','function S','function D','w=','import{']:
    i=t.find(kw)
    print('===',kw,i)
    if i>=0: print(t[max(0,i-800):i+1400])
