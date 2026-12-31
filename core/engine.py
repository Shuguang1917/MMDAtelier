from pathlib import Path
import struct as st
import numpy as np
import datetime

bone=np.dtype('S15,<u4,3<f4,4<f4,(64,)u1')
cam=np.dtype('<u4,<f4,3<f4,3<f4,S29')
def encode(k):return k.encode('cp932')
def norm(v):return np.linalg.norm(v,axis=-1,keepdims=True)
def unit(v):return v/np.maximum(norm(v),1e-10)
def mul(a,b):
    x,w=a[...,:3],a[...,3:]
    y,z=b[...,:3],b[...,3:]
    return np.concatenate([w*y+z*x+np.cross(x,y),w*z-(x*y).sum(-1,keepdims=True)],-1)
def rot(q,v):
    x=q[...,:3]
    return v+2*np.cross(x,np.cross(x,v)+q[...,3:]*v)
def turn(v):
    a=norm(v)/2
    return np.concatenate([unit(v)*np.sin(a),np.cos(a)],-1)

def sample(keys,t):
    idx=np.searchsorted(keys['f1'],t)
    a=keys[np.maximum(0,idx-1)]
    b=keys[np.minimum(idx,len(keys)-1)]
    start=a['f1'].astype(float)
    u=((t-start)/np.maximum(1,b['f1']-start)).clip(0,1)[:,None]
    x,y,z,w=(b['f4'][:,:16].reshape(-1,4,4).astype(float)/127).transpose(1,0,2)
    def bez(h,l,r):return 3*h*(1-h)*((1-h)*l+h*r)+h**3
    lo,hi=0.,1.
    for _ in range(13):
        h=(lo+hi)/2
        test=bez(h,x,z)<u
        lo,hi=np.where(test,h,lo),np.where(test,hi,h)
    f=np.where((u==0)|(u==1),u,bez(h,y,w))
    p=a['f2']+(b['f2']-a['f2'])*f[:,:3]
    l,r=unit(a['f3'].astype(float)),unit(b['f3'].astype(float))
    dot=(l*r).sum(1,keepdims=True)
    r=np.where(dot<0,-r,r)
    angle=np.arccos(abs(dot).clip(0,1))
    v=f[:,3:]
    q=np.where(angle<1e-5,l*(1-v)+r*v,l*np.sin(angle*(1-v))+r*np.sin(angle*v))
    return p,unit(q)

def avoid(a,pos,parent,padding,log,max_angle=22,iterations=12,refine=True):
    end=int(a['f1'].max())
    if end>60000:raise ValueError('避碰支持到 60000 帧，请分段或关闭避碰')
    t=np.arange(end+1)
    tracks={}
    for i,k in enumerate(a['f0']):tracks.setdefault(k.decode('cp932','replace'),[]).append(i)
    cache={}
    def fk(k):
        if k in cache:return cache[k]
        par=parent[k]
        loc=pos[k]-(pos[par] if par else 0)
        q=np.array([[0.,0.,0.,1.]])
        if k in tracks:
            delta,q=sample(np.sort(a[tracks[k]],order='f1'),t)
            loc=loc+delta
        local=q
        if par:
            p,r,_=fk(par)
            loc=p+rot(r,loc);q=mul(r,q)
        cache[k]=loc,q,local
        return cache[k]
    required=['左腕','右腕','首','上半身']
    if any(k not in pos for k in required):
        log.append('缺少标准肩颈或上半身骨，跳过避碰');return a
    width=np.linalg.norm(pos['左腕']-pos['右腕'])
    head,hq,_=fk('頭')
    neck=fk('首')[0]
    base=fk('上半身')[0]
    centers=np.stack([np.broadcast_to(v,(len(t),3)) for v in
        [head+rot(hq,[0,width*.32,-width*.04]),base,base*.65+neck*.35,base*.32+neck*.68]],1)
    radii=width*(np.array([.62,.58,.61,.63])+padding)
    for side in '左右':
        arm,elbow,wrist=[side+k for k in ('腕','ひじ','手首')]
        if arm not in tracks or elbow not in pos or wrist not in pos:
            log.append(side+'臂缺少标准动作或骨骼，跳过');continue
        origin,world,local=fk(arm)
        e=fk(elbow)[0]-origin
        w=fk(wrist)[0]-origin
        targets=centers-origin[:,None,:]
        def score(v,normal=False):
            q=turn(v)
            x=rot(q,e)[:,None,:]
            d=rot(q,w-e)[:,None,:]
            s=(((targets-x)*d).sum(-1,keepdims=True)/np.maximum(1e-8,norm(d)**2)).clip(0,1)
            near=x+s*d
            diff=near-targets
            depth=np.maximum(0,radii-norm(diff)[...,0])
            gradient=np.cross(near,unit(diff))
            if normal:
                # A damped one-contact step about the shoulder for residual penetrations.
                ix=np.arange(len(depth));idx=depth.argmax(1)
                g=gradient[ix,idx]
                length2=(g*g).sum(-1,keepdims=True)+max(1e-8,.002*width*width)
                step=g*(depth[ix,idx,None]+width*.0005)/length2
                step*=np.minimum(1,np.deg2rad(3)/np.maximum(norm(step),1.e-8))
                step[depth.max(1)<width*.002]=0
                return depth.max(1),step
            force=gradient*depth[...,None]
            return depth.max(1),force.sum(1)/np.maximum(.01,norm(w)**2)
        v=np.zeros((len(t),3))
        before,_=score(v)
        for _ in range(iterations):
            _,step=score(v)
            v+=step
            v*=np.minimum(1,np.deg2rad(max_angle)/np.maximum(norm(v),1e-9))
            v=.6*v+.2*np.vstack([v[:1],v[:-1]])+.2*np.vstack([v[1:],v[-1:]])
        if refine and width>.001:
            # Spread adjustments over neighbouring frames, then accept non-worsening proposals.
            for _ in range(min(8,iterations)):
                worst,step=score(v,True)
                if not (worst>width*.005).any():break
                pad=np.pad(step,((2,2),(0,0)))
                neighbors=[pad[k:k+len(t)] for k in range(5)]
                impulse=sum(wgt*neighbor for wgt,neighbor in zip((.096,.225,.358,.225,.096),neighbors))
                proposal=v+impulse*1.55
                proposal*=np.minimum(1,np.deg2rad(max_angle)/np.maximum(norm(proposal),1.e-9))
                alt,_=score(proposal)
                accept=(alt<=worst+width*.00005)
                v[accept]=proposal[accept]
        after,_=score(v)
        bad=after>before+1e-5
        v[bad]=0
        after[bad]=before[bad]
        residual=np.flatnonzero(after>width*.005)
        log.append('%s臂代理碰撞帧 %d → %d（总计 %d 帧）'%(side,(before>width*.005).sum(),len(residual),len(t)))
        if len(residual):
            groups=np.split(residual,np.flatnonzero(np.diff(residual)>1)+1)
            log.append('复查 '+', '.join(str(g[0]) if len(g)==1 else '%d–%d'%(g[0],g[-1]) for g in groups[:128])+(' …' if len(groups)>128 else ''))
        if norm(v).max()<1e-6:continue
        new=np.zeros(len(t),bone)
        new['f0']=encode(arm);new['f1']=t
        new['f2']=sample(np.sort(a[tracks[arm]],order='f1'),t)[0]
        new['f3']=unit(mul(local,turn(rot(world*[-1,-1,-1,1],v))))
        curve=[20]*8+[107]*8
        new['f4']=sum([curve[j:]+[0]*j for j in range(4)],[])
        # Append replacements after both arms have been evaluated against original indices.
        a=np.concatenate([a,new])
        a['f0'][tracks[arm]]=b''
    return a[a['f0']!=b'']


