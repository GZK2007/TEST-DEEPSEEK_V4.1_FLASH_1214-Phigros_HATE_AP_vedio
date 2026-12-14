import urllib.request, re, os
base='https://phigros.tools'
files=['/assets/chart-player-S3daR3_Z.js','/assets/charts._id_-S3daR3_Z.js','/assets/charts._id-BXSBIy7r.js','/assets/charts._id-C-rlyiSz.js','/assets/charts._id-DKyuc7px.js','/assets/song-play-6KbPZF9F.js','/game.json']
for f in files:
    try:
        r=urllib.request.Request(base+f, headers={'User-Agent':'Mozilla/5.0'})
        d=urllib.request.urlopen(r,timeout=30).read()
        out='analysis/'+os.path.basename(f.split('?')[0])
        open(out,'wb').write(d)
        print(f, len(d), '->', out)
    except Exception as e:
        print('FAIL',f,repr(e))
