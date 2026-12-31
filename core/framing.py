from engine import np,cam,rot,mul,sample

def bake(c,last):
    c=np.sort(c,order='f0')
    t=c['f0'].astype(int)
    end=max(last,int(t[-1]))
    if end>60000:raise ValueError('逐帧模式最多 60000 帧，请改用关键帧模式')
    if np.any(np.diff(t)==0):raise ValueError('镜头有重复帧，请改用关键帧模式')
    frames=np.arange(t[0],end+1)
    j=np.searchsorted(t,frames).clip(0,len(t)-1)
    i=np.maximum(j-1,0)
    a,b=c[i],c[j]
    u=((frames-t[i])/np.maximum(1,t[j]-t[i])).clip(0,1)[:,None]
    x,z,y,w=(b.view('u1').reshape(-1,61)[:,32:56].reshape(-1,6,4)/127).transpose(2,0,1)
    def curve(h,l,r):return 3*h*(1-h)*(l*(1-h)+r*h)+h**3
    lo,hi=0.,1.
    for _ in range(16):
        h=(lo+hi)*.5
        test=curve(h,x,z)<u
        lo,hi=np.where(test,h,lo),np.where(test,hi,h)
    f=np.where(u>=1,1,curve(h,y,w))
    result=a.copy()
    result['f0']=frames
    for k,s in [('f2',slice(0,3)),('f3',slice(3,4)),('f1',4)]:
        result[k]=a[k]+(b[k]-a[k])*f[:,s]
    def angles(v):return v.view('u1').reshape(-1,61)[:,56:60].copy().view('<u4').ravel().astype(float)
    angle=np.rint(angles(a)+(angles(b)-angles(a))*f[:,5]).astype('<u4')
    result.view('u1').reshape(-1,61)[:,56:60]=angle.view('u1').reshape(-1,4)
    result[frames>t[-1]]=c[-1]
    result['f0']=frames
    result[t-t[0]]=c
    return result

def anchors(pos,parents,a,t):
    cache={}
    tracks={}
    if a is not None:
        for i,k in enumerate(a['f0']):tracks.setdefault(k.decode('cp932','replace'),[]).append(i)
    def fk(k):
        if k not in cache:
            par=parents[k]
            p=pos[k]-(pos[par] if par else 0)
            q=np.array([[0.,0.,0.,1.]])
            if k in tracks:
                dp,q=sample(np.sort(a[tracks[k]],order='f1'),t)
                p=p+dp
            if par:
                up,r=fk(par)
                p=up+rot(r,p)
                q=mul(r,q)
            cache[k]=np.broadcast_to(p,(len(t),3)),q
        return cache[k]
    def pair(k,fallback):
        if all(side+k in pos for side in '左右'):return sum(fk(side+k)[0] for side in '左右')/2
        return fk(fallback)[0] if fallback in pos else fk('頭')[0]
    eye=pair('目','頭')
    shoulder=pair('腕','首')
    hip=pair('足','下半身')
    base=next((k for k in ('グルーブ','センター','全ての親') if k in pos),None)
    travel=fk(base)[0]-pos[base] if base else np.zeros_like(eye)
    return eye,shoulder,hip,travel

def adapt(c,src,sp,pos,parent,a,b,scale,mode,log,focus="auto",mix=1):
    if mode==0:return c
    if mode==2:
        c=bake(c,int(a['f1'].max()) if a is not None else 0)
    t=c['f0'].astype(float)
    eye,shoulder,hip,travel=anchors(src,sp,a,t)
    eye2,shoulder2,hip2,travel2=anchors(pos,parent,b,t)
    center=c['f2'].astype(float)
    h=src['頭'][1]
    fov=c.view('u1').reshape(-1,61)[:,56:60].copy().view('<u4').ravel().clip(1,175)
    span=2*np.abs(c['f1'])*np.tan(np.deg2rad(fov)/2)
    def smooth(x):
        x=x.clip(0,1)
        return x*x*(3-2*x)
    near=smooth((1.05-span/h)/.8)
    def weight(p,radius):
        return smooth(1-np.linalg.norm(center-p,axis=1)/(h*radius))
    face=near*weight(eye,.32)
    chest=(1-face)*near*weight(shoulder,.38)
    waist=(1-face-chest)*near*weight(hip,.36)
    if focus!='auto':
        # Manual local anchor weights decay outside close and medium shots.
        base=np.clip(near+0.32,0,1)
        face,chest,waist=[base if focus==k else np.zeros_like(base) for k in ('eyes','chest','waist')]
    face*=mix;chest*=mix;waist*=mix
    def ratio(k):
        if not all(s+k in p for s in '左右' for p in (src,pos)):return scale
        width=lambda p:np.linalg.norm(p['左'+k]-p['右'+k])
        if width(src)<.001 or width(pos)<.001:return scale
        return np.clip(width(pos)/width(src),scale*.78,scale*1.28)
    delta=travel2-scale*travel
    shifted=center*scale+delta
    factor=np.full(len(c),scale)
    for w,p,q,k in [(face,eye,eye2,'目'),(chest,shoulder,shoulder2,'腕'),(waist,hip,hip2,'足')]:
        local=ratio(k)
        shifted+=w[:,None]*(q-scale*p-delta+(center-p)*(local-scale))
        factor+=w*(local-scale)
    c['f2']=shifted
    c['f1']*=factor
    log.append('构图采样 %d 帧，眼部权重超过 50%% 的帧数 %d，胸腰权重超过 50%% 的帧数 %d'%(len(c),(face>.5).sum(),((chest+waist)>.5).sum()))
    return c


