import re
t=open('analysis/chart_page.html',encoding='utf-8',errors='replace').read()
scripts=[m.group(1).strip() for m in re.finditer(r'<script[^>]*>(.*?)</script>', t, re.S) if m.group(1).strip()]
s=max(scripts,key=len)
open('analysis/router_inline.js','w',encoding='utf-8').write(s)
print(len(s))
print(s[:3000])
