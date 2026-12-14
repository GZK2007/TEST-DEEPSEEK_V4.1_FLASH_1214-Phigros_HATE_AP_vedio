import numpy as np, math, json

# ---------- Canvas / screen mapping ----------
CANVAS_W, CANVAS_H = 2560, 1440
GAME_W, GAME_H = 1440, 1080
SCALE = 1268.0 / GAME_W                      # 0.880555...
SCREEN_W = GAME_W*SCALE                      # 1268.0
SCREEN_H = GAME_H*SCALE                      # 951.0
SCREEN_X0 = (CANVAS_W - SCREEN_W)/2.0        # 646.0
SCREEN_Y0 = 27.0
TABLET_MARGIN = 18.0

def game_to_final(p):
    p=np.asarray(p,float)
    return np.stack([SCREEN_X0 + SCALE*p[...,0], SCREEN_Y0 + SCALE*p[...,1]],axis=-1)

# ---------- Hand specs (final pixel coords) ----------
# id: (hand, name, base offset (x,y from palm centre; y negative = toward fingers), length, radius)
HAND_SCALE = 1.35
FINGER_SPECS = {
    0: ('L','pinky',  (-108.0,-124.2),256.5, 27.0),
    1: ('L','ring',   ( -43.2,-148.5),297.0, 31.05),
    2: ('L','middle', (  29.7,-162.0),324.0, 32.4),
    3: ('L','index',  (  97.2,-143.1),297.0, 31.05),
    4: ('L','thumb',  ( 151.2, -24.3),270.0, 33.75),
    5: ('R','thumb',  (-151.2, -24.3),270.0, 33.75),
    6: ('R','index',  ( -97.2,-143.1),297.0, 31.05),
    7: ('R','middle', ( -29.7,-162.0),324.0, 32.4),
    8: ('R','ring',   (  43.2,-148.5),297.0, 31.05),
    9: ('R','pinky',  ( 108.0,-124.2),256.5, 27.0),
}
# rest angle from vertical-up (positive toward +x) and rest extension ratio
REST_ANGLE = {
    0:-0.20, 1:-0.08, 2:0.0, 3:0.07, 4:0.48,
    5:-0.48, 6:-0.07, 7:0.0, 8:0.08, 9:0.20,
}
REST_EXT = 0.82
HOME_C = {'L':np.array([990.0,1180.0]), 'R':np.array([1570.0,1180.0])}
PALM_HALF_W = 178.2
PALM_HALF_H = 151.2
PALM_THICK = 62.1
WRIST_OFFSET_Y = 135.0
MIN_EXT = 0.40

def base_pos(fid, C):
    side,name,off,L,r = FINGER_SPECS[fid]
    return np.asarray(C,float) + np.asarray(off,float)

def rest_tip(fid, C):
    side,name,off,L,r = FINGER_SPECS[fid]
    B = base_pos(fid, C)
    a = REST_ANGLE[fid]
    return B + REST_EXT*L*np.array([math.sin(a), -math.cos(a)])

def arc_chain(base, target, L, side=1.0, nseg=3, max_theta=4.2, min_theta=0.02):
    B=np.asarray(base,float); T=np.asarray(target,float)
    v=T-B; d=float(np.linalg.norm(v))
    if d < 1e-6: v=np.array([0,-1e-5]); d=1e-5
    ratio=d/L
    if ratio >= 0.9995:
        return np.linspace(B,T,nseg+1), d, 0.0, True
    # solve 2*sin(theta/2)/theta = ratio
    lo=1e-4; hi=max_theta
    # f decreasing from 1 to value at hi
    for _ in range(60):
        mid=(lo+hi)/2
        f=2*math.sin(mid/2)/mid
        if f>ratio: lo=mid
        else: hi=mid
    theta=(lo+hi)/2
    if theta>max_theta and ratio<2*math.sin(max_theta/2)/max_theta:
        theta=max_theta
    R=L/theta
    e1=v/d
    n=np.array([-e1[1],e1[0]])*side
    chord_mid=(B+T)/2
    center=chord_mid - n*(R*math.cos(theta/2))
    # orthonormal bow axis
    e2=n - np.dot(n,e1)*e1
    e2=e2/np.linalg.norm(e2)
    pts=[]
    for i in range(nseg+1):
        ang=theta*i/nseg
        pts.append(center + R*(math.cos(ang)*e1 + math.sin(ang)*e2))
    pts=np.asarray(pts)
    # actual chord ratio check: if we clamped theta, endpoint may not match target
    ok=np.linalg.norm(pts[-1]-T)<1e-3 or ratio>=2*math.sin(max_theta/2)/max_theta-1e-3
    # if clamped theta, scale final position? keep chain but mark not reaching
    return pts, d, theta, ok

def _finger_constraint(fid, target, C, dpref=0.90, dmin=MIN_EXT, dmax=0.985):
    side,name,off,L,r=FINGER_SPECS[fid]
    B=np.asarray(C,float)+np.asarray(off,float)
    v=np.asarray(target,float)-B; d=float(np.linalg.norm(v))
    if d<1e-6: return 0.0, np.array([0.0,-1.0]), 0.0
    u=v/d
    return d, u, dpref*L

def palm_constraints_satisfied(targets, fids, C, tol=0.0):
    if len(fids)==0: return True
    viol=0.0
    for fid,t in zip(fids,targets):
        L=FINGER_SPECS[fid][3]
        d,_,_=_finger_constraint(fid,t,C)
        if d>0.985*L+tol: viol=max(viol,d-0.985*L)
        if d<MIN_EXT*L-tol: viol=max(viol,MIN_EXT*L-d)
    return viol

def solve_palm(targets, fids, c_prev=None, dpref=0.90, w_prev=0.12, iters=120, c_home=None, w_home=0.0):
    targets=[np.asarray(t,float) for t in targets]
    fids=list(fids); n=len(fids)
    if n==0:
        return (None, 0.0, 0.0)
    # initial: under targets
    cand=[]
    for fid,t in zip(fids,targets):
        side,name,off,L,r=FINGER_SPECS[fid]
        cand.append(t - np.asarray(off,float) + np.array([0.0, dpref*L]))
    C=np.mean(cand,axis=0)
    if c_prev is not None:
        C=0.7*C+0.3*np.asarray(c_prev,float)
    # bounds to keep palm in frame
    xmin,xmax=190.0,CANVAS_W-190.0
    ymin,ymax=220.0,1290.0
    C=np.clip(C,[xmin,ymin],[xmax,ymax])
    lr=0.25
    for it in range(iters):
        grad=np.zeros(2)
        for fid,t in zip(fids,targets):
            L=FINGER_SPECS[fid][3]
            d,u,d0=_finger_constraint(fid,t,C,dpref=dpref)
            if d<1e-6: continue
            res=d-d0
            grad += -2.0*res*u
        if c_prev is not None:
            grad += 2.0*w_prev*(C-np.asarray(c_prev,float))
        if c_home is not None:
            grad += 2.0*w_home*(C-np.asarray(c_home,float))
        # scale step
        C = C - (lr/(1.0+0.02*it))*grad
        # hard-ish projection for constraints
        for _ in range(2):
            for fid,t in zip(fids,targets):
                L=FINGER_SPECS[fid][3]
                d,u,_=_finger_constraint(fid,t,C)
                if d>0.985*L:
                    C += u*0.5*(d-0.985*L)
                elif d<MIN_EXT*L and d>1e-6:
                    C -= u*0.5*(MIN_EXT*L-d)
        C=np.clip(C,[xmin,ymin],[xmax,ymax])
    viol=0.0
    for fid,t in zip(fids,targets):
        L=FINGER_SPECS[fid][3]
        d,u,_=_finger_constraint(fid,t,C)
        viol=max(viol, d-0.985*L, MIN_EXT*L-d)
    # cost
    cost=0.0
    for fid,t in zip(fids,targets):
        L=FINGER_SPECS[fid][3]
        d,u,d0=_finger_constraint(fid,t,C,dpref=dpref)
        cost += (d-d0)**2
    if c_prev is not None:
        cost += w_prev*float(np.sum((C-np.asarray(c_prev,float))**2))
    if c_home is not None:
        cost += w_home*float(np.sum((C-np.asarray(c_home,float))**2))
    return C, max(0.0,viol), cost

def project_palm(targets, fids, C, iters=80):
    C=np.asarray(C,float).copy()
    targets=[np.asarray(t,float) for t in targets]; fids=list(fids)
    xmin,xmax=190.0,CANVAS_W-190.0; ymin,ymax=220.0,1290.0
    for it in range(iters):
        maxm=0.0
        for fid,t in zip(fids,targets):
            L=FINGER_SPECS[fid][3]
            d,u,_=_finger_constraint(fid,t,C)
            if d>0.985*L:
                mv=(d-0.985*L)*0.6; C += u*mv; maxm=max(maxm,mv)
            elif d<MIN_EXT*L and d>1e-6:
                mv=(MIN_EXT*L-d)*0.6; C -= u*mv; maxm=max(maxm,mv)
        C=np.clip(C,[xmin,ymin],[xmax,ymax])
        if maxm<1e-4: break
    viol=0.0
    for fid,t in zip(fids,targets):
        L=FINGER_SPECS[fid][3]
        d,u,_=_finger_constraint(fid,t,C)
        viol=max(viol,d-0.985*L,MIN_EXT*L-d)
    return C, max(0.0,viol)

if __name__=='__main__':
    # sanity checks
    for fid,(side,name,off,L,r) in FINGER_SPECS.items():
        C=HOME_C[side]; T=rest_tip(fid,C)
        pts,d,th,ok=arc_chain(base_pos(fid,C),T,L,side=1 if off[0]>=0 else -1)
        print(fid,side,name,'rest d/L',round(d/L,3),'theta',round(th,2),'ok',ok,'pts',np.round(pts,1).tolist())
    # extreme chord tests
    notes=json.load(open('analysis/note_targets.json',encoding='utf-8'))
    for ids in [[337,347,357,369],[817,818,819,820]]:
        Ts=[game_to_final([notes[i]['nominalX'],notes[i]['nominalY']]) for i in ids]
        print('ids',ids,'final targets',[np.round(t,1).tolist() for t in Ts])
        # try both hands groups simple
        for split in range(len(ids)+1):
            fids=([0,1,2,3,4][:split])+([5,6,7,8,9][:len(ids)-split])
            if len(fids)!=len(ids): continue
            C,v,c=solve_palm(Ts,fids,c_prev=HOME_C['L'] if split>0 else HOME_C['R'])
            print(' split',split,'fids',fids,'C',np.round(C,1).tolist(),'viol',round(v,2))
