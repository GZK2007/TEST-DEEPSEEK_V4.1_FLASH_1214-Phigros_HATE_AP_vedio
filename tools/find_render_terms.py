from pathlib import Path
s=Path('analysis/render-DzoN0_L_.js').read_text(encoding='utf-8')
for term in ['isSubtract','blockAreaList','globalCompositeOperation']:
    print('TERM',term)
    i=0
    while True:
        i=s.find(term,i)
        if i<0: break
        print(i, s[max(0,i-350):i+450])
        print('---')
        i+=len(term)
