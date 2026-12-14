import re
for fn in ['chart-player-S3daR3_Z.js','song-play-6KbPZF9F.js','charts._id-BXSBIy7r.js']:
    t=open('analysis/'+fn,encoding='utf-8',errors='replace').read()
    print('====',fn,len(t))
    for pat in [r'fetch\([^)]*\)', r'["\'][^"\']*(?:json|api|chart|song)[^"\']*["\']', r'https?://[^"\']+']:
        hits=re.findall(pat,t,flags=re.I)
        print(pat, hits[:30])
