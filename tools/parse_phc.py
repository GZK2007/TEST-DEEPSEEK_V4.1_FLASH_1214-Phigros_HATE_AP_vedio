import struct, json, collections, os, re
def parse(outdir='analysis'):
    b0=open(os.path.join(outdir,'phc_out0.bin'),'rb').read(); b1=open(os.path.join(outdir,'phc_out1.bin'),'rb').read(); b2=open(os.path.join(outdir,'phc_out2.bin'),'rb').read(); b3=open(os.path.join(outdir,'phc_out3.bin'),'rb').read()
    t=struct.unpack('<%dd'%(len(b0)//8), b0); n1=struct.unpack('<%dd'%(len(b1)//8), b1); e2=struct.unpack('<%df'%(len(b2)//4), b2)
    fmt=t[0]; offset=t[1]; nlines=int(t[2]); extra_len=int(t[3])
    s=b3.decode('utf-8','replace')
    dec=json.JSONDecoder(); blocks,endpos=dec.raw_decode('{'+s[1:]); extras={}
    print('block JSON end char',endpos,'total chars',len(s))
    i=4; a=0; o=0; lines=[]
    def parse_notes(cnt):
        nonlocal a
        out=[]
        for _ in range(cnt):
            out.append(dict(type=n1[a],time=n1[a+1],positionX=n1[a+2],holdTime=n1[a+3],speed=n1[a+4],floorPosition=n1[a+5])); a+=6
        return out
    def parse_speed(cnt):
        nonlocal o
        out=[]
        for _ in range(cnt):
            out.append(dict(startTime=e2[o],endTime=e2[o+1],value=e2[o+2],floorPosition=e2[o+3])); o+=4
        return out
    def parse_ev(cnt):
        nonlocal o
        out=[]
        for _ in range(cnt):
            out.append(dict(startTime=e2[o],endTime=e2[o+1],start=e2[o+2],end=e2[o+3],start2=e2[o+4],end2=e2[o+5])); o+=6
        return out
    for li in range(nlines):
        bpm=t[i]; nspeed=int(t[i+1]); nabove=int(t[i+2]); nbelow=int(t[i+3]); nmove=int(t[i+4]); nrot=int(t[i+5]); ndis=int(t[i+6]); i+=7
        sp=parse_speed(nspeed)
        na=parse_notes(nabove); nb=parse_notes(nbelow)
        mv=parse_ev(nmove); rt=parse_ev(nrot); ds=parse_ev(ndis)
        lines.append(dict(index=li,bpm=bpm,speedEvents=sp,notesAbove=na,notesBelow=nb,judgeLineMoveEvents=mv,judgeLineRotateEvents=rt,judgeLineDisappearEvents=ds))
    notes=[dict(n,line=l['index'],below=below) for l in lines for below,arr in ((False,l['notesAbove']),(True,l['notesBelow'])) for n in arr]
    print('format',fmt,'offset',offset,'lines',nlines,'extra_len',extra_len,'float index',i,'note index',a,'event index',o,'expected events floats',len(e2))
    print('blockJSON keys', list(blocks.keys()))
    for k,v in blocks.items():
        print(' ',k,type(v).__name__, len(v) if hasattr(v,'__len__') else '')
    if 'blockAreaList' in blocks:
        bal=blocks['blockAreaList']; print('blockAreaList count',len(bal))
        for bi,b in enumerate(bal[:10]):
            print(' block',bi,{k:(v if not isinstance(v,(list,dict)) else ('len='+str(len(v)) if isinstance(v,list) else v)) for k,v in b.items() if k!='rotateEvents'})
            if 'rotateEvents' in b: print('   rotateEvents n=',len(b['rotateEvents']),'first',b['rotateEvents'][:2])
        print(' block time range', min(b.get('appearTime',0) for b in bal), max(b.get('disappearTime',0) for b in bal), 'subtract count',sum(1 for b in bal if b.get('isSubtract')))
    print('extras keys', list(extras.keys())[:30], 'sizes', {k:(len(v) if hasattr(v,'__len__') else v) for k,v in extras.items() if k in ('textures','gifs','videos','vars','files','data')})
    cnt=collections.Counter(int(n['type']) for n in notes)
    print('notes',len(notes),'types',cnt,'lines',len(lines))
    print('first notes',sorted(notes,key=lambda n:n['time'])[:8])
    print('last notes',sorted(notes,key=lambda n:(n['time']+n['holdTime']))[-5:])
    print('time min/max start',min(n['time'] for n in notes), max(n['time'] for n in notes), 'max end',max(n['time']+n['holdTime'] for n in notes))
    print('hold notes',sum(1 for n in notes if n['holdTime']>0),'flick',cnt.get(4),'drag',cnt.get(2))
    print('parse counts',{'speedEvents':sum(len(l['speedEvents']) for l in lines),'move':sum(len(l['judgeLineMoveEvents']) for l in lines),'rotate':sum(len(l['judgeLineRotateEvents']) for l in lines),'disappear':sum(len(l['judgeLineDisappearEvents']) for l in lines)})
    json.dump(dict(notes=notes,lines=lines),open(os.path.join(outdir,'chart_dump.json'),'w',encoding='utf-8'),ensure_ascii=False)
    json.dump(dict(blockAreaList=blocks.get('blockAreaList',[])),open(os.path.join(outdir,'block_areas.json'),'w',encoding='utf-8'),ensure_ascii=False)
    json.dump(extras,open(os.path.join(outdir,'extras.json'),'w',encoding='utf-8'),ensure_ascii=False)
    return notes,lines,blocks,extras
if __name__=='__main__':
    parse()
