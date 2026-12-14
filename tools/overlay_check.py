import cv2,json,math,os
notes=json.load(open('analysis/hit_positions.json',encoding='utf-8'))
src=next(iter([os.path.join('source',f) for f in os.listdir('source') if f.lower().endswith('.mp4')]))
cap=cv2.VideoCapture(src)
fps=cap.get(cv2.CAP_PROP_FPS); print('fps',fps,'frames',cap.get(cv2.CAP_PROP_FRAME_COUNT))
for t in [13.0667,20.0,35.6333,106.0,164.5]:
    idx=round(t*fps); cap.set(cv2.CAP_PROP_POS_FRAMES,idx); ok,img=cap.read()
    if not ok: print('fail',t); continue
    for n in notes:
        if abs(n['sec']-t)<=0.04:
            cv2.circle(img,(round(n['noteX']),round(n['noteY'])),28,(0,0,255),3)
            cv2.putText(img,f"{n['type']} {n['sec']:.2f}",(round(n['noteX'])-30,round(n['noteY'])-35),cv2.FONT_HERSHEY_SIMPLEX,0.6,(0,0,255),2)
    cv2.imwrite(f'analysis/overlay_{t:.1f}.png',img)
    print(t,'idx',idx,'notes',[ (n['type'],round(n['sec'],3),round(n['noteX']),round(n['noteY'])) for n in notes if abs(n['sec']-t)<=0.04])
