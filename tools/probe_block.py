import json
s=open('analysis/phc_out3.bin','rb').read().decode('utf-8','replace')
print('len chars',len(s),'s0..5',repr(s[:5]))
for end in (11177324,11177323,11177325):
    st='{'+s[1:end]+'}'
    try:
        obj=json.loads(st); print('success end',end,'keys',list(obj.keys())[:5])
    except Exception as e:
        print('fail end',end,type(e).__name__,str(e)[:120])
# raw_decode
try:
    obj,idx=json.JSONDecoder().raw_decode('{'+s[1:])
    print('rawdecode object end char',idx,'keys',list(obj.keys())[:5], 'char at idx',repr(s[idx]), 'byte context')
    print('s around idx',repr(s[idx-50:idx+50]))
except Exception as e:
    print('raw fail',e)
