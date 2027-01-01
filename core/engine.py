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

from functools import lru_cache

@lru_cache(maxsize=3)
def chest_surface(model):
    """Front depths in neck-relative shoulder-width units."""
    pos,_=model.skeleton()
    if not all(k in pos for k in ('左腕','右腕','首')):return None
    width=np.linalg.norm(pos['左腕']-pos['右腕'])
    ids=[i for i,b in enumerate(model.bones) if b[0].startswith(('上半身','左胸','右胸','胸','首根元'))]
    if width<.001 or not ids or model.nv>1100000 or len(model.bones)>15000 or model.index_count>7500000:return None
    a=np.frombuffer(model.mesh(),'<f4',count=model.nv*16).reshape(-1,16)
    primary=a[np.arange(len(a)),8+a[:,12:].argmax(1)]
    v=(a[np.isin(primary,ids),:3]*[1,1,-1]-pos['首'])/width
    v=v[(abs(v[:,0])<.39)&(v[:,2]<-.04)&(v[:,2]>-.95)]
    levels=np.linspace(-1.25,0,16)
    values=[]
    for y in levels:
        z=-v[abs(v[:,1]-y)<.09,2]
        values.append(np.percentile(z,94) if len(z)>=5 else np.nan)
    ok=np.isfinite(values)
    if ok.sum()<4:return None
    return levels,np.interp(levels,levels[ok],np.asarray(values)[ok])

def guard_hand(v,points,elbow,offset,chest,width,surface,margin,limit,score):
    """Keep near-side gestures in front of the torso without reposing the fingers."""
    facing=rot(chest,[0.,0.,-1.])
    inv=chest[:,None,:]*[-1,-1,-1,1]
    x,y,z=(rot(inv,points+offset)/width).transpose(2,0,1)
    gate=np.minimum.reduce([(.56-abs(x))/.18,(y+1.32)/.17,(.10-y)/.13,(-z-.035)/.17]).clip(0,1)
    gate=gate*gate*(3-2*gate)
    axis=unit(np.cross(elbow,points[:,0]-elbow))
    arm=points-elbow[:,None,:]
    base=v.copy()
    bound=score(v)[0]+width*.0005
    rows=np.arange(len(v))
    def probe(u,d):
        q=turn(u)
        limb=rot(turn(d)[:,None,:],arm)
        r=rot(q[:,None,:],limb+elbow[:,None,:])
        pos=rot(inv,r+offset)/width
        safe=np.interp(pos[:,:,1],*surface)+.068+margin
        depth=width*(pos[:,:,2]-z+gate*np.maximum(0,safe+z))
        depth[gate<=0]=0
        k=depth.argmax(1)
        g=np.cross(r[rows,k],facing)
        h=np.cross(limb[rows,k],rot(q*[-1,-1,-1,1],facing))
        return depth[rows,k].clip(0),g,axis*(axis*h).sum(-1,keepdims=True)
    def cap(q,angle):
        return q*np.minimum(1,angle/np.maximum(norm(q),1e-9))
    d=np.zeros_like(v)
    before=probe(d,d)[0]
    maxrad=np.deg2rad(limit)
    if not np.any(probe(v,d)[0]>width*.001):return d,before,probe(v,d)[0]
    for j in range(10):
        depth,g,h=probe(v,d)
        if depth.max()<width*.001:break
        # Share rotation across shoulder and elbow so the hands stay high.
        dist=(depth[:,None]+width*.001)/((2*g*g+h*h).sum(-1,keepdims=True)+.008*width**2)
        dist[depth<width*.001]=0
        u=cap(v+cap(2*g*dist,.15),maxrad)
        w=cap(d+cap(h*dist,.15),maxrad)
        if j<6:
            def smooth(r):
                a=np.pad(r,((1,1),(0,0)),mode='edge')
                return .2*a[:-2]+.6*a[1:-1]+.2*a[2:]
            u=cap(base+smooth(u-base),maxrad);w=smooth(w)
        ok=probe(u,w)[0]<=depth+width*.0002
        v[ok]=u[ok];d[ok]=w[ok]
    # Smooth correction angles across the approach and release. Reproject
    # the elbow onto its hinge and reject any new forearm contact.
    def smooth5(a):
        p=np.pad(a,((2,2),(0,0)),mode='edge')
        return (p[:-4]+4*p[1:-3]+6*p[2:-2]+4*p[3:-1]+p[4:])/16
    for _ in range(3):
        u=cap(base+smooth5(v-base),maxrad)
        w=axis*smooth5((d*axis).sum(-1,keepdims=True))
        for j in range(4):
            depth,g,h=probe(u,w)
            if depth.max()<width*.002:break
            h[(norm(w)[:,0]>maxrad-.001)&((w*h).sum(1)>0)]=0
            scale=np.where(depth>width*.001,depth+width*.0005,0)[:,None]/((g*g+h*h).sum(-1,keepdims=True)+.005*width**2)
            u=cap(u+cap(g*scale,.06),maxrad)
            w=cap(w+cap(h*scale,.06),maxrad)
        valid=(probe(u,w)[0]<=np.maximum(probe(v,d)[0],width*.003))&(score(u,False,rot(turn(w),arm[:,0]))[0]<=bound)
        v[valid]=u[valid];d[valid]=w[valid]
    # Retain the arm-only solution if an adjustment makes the forearm worse.
    bad=(score(v,False,rot(turn(d),arm[:,0]))[0]>bound)|(probe(v,d)[0]>np.maximum(probe(base,np.zeros_like(d))[0],width*.003))
    v[bad]=base[bad];d[bad]=0
    return d,before,probe(v,d)[0]

def avoid(a,pos,parent,padding,log,max_angle=22,iterations=12,refine=True,surface=None):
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
        full_e,full_w,full_targets=[np.broadcast_to(arr,(len(t),*arr.shape[1:])) for arr in (e,w,targets)]
        def score(v,normal=False,sl=slice(None),fore=None):
            e,w,targets=full_e[sl],full_w[sl],full_targets[sl]
            q=turn(v)
            x=rot(q,e)[:,None,:]
            d=rot(q,w-e if fore is None else fore)[:,None,:]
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
        if surface is not None and width>.001:
            keys=[side+finger+joint for finger in ('親指','人指','中指','薬指','小指') for joint in ('１','２','３','先') if side+finger+joint in pos]
            if keys and elbow in tracks:
                chest=fk('上半身2' if '上半身2' in pos else '上半身')[1]
                points=[w]+[fk(k)[0]-origin for k in keys]
                points.extend((w+p)*.5 for k,p in zip(keys,points[1:]) if k.endswith('１'))
                hb=[];ha=[];d=np.zeros_like(v);arm_only=v.copy()
                for start in range(0,len(t),2048):
                    end=min(start+2048,len(t))
                    lo=max(0,start-16)
                    sl=slice(lo,end+16)
                    keep=slice(start-lo,end-lo)
                    u=arm_only[sl].copy()
                    delta,b0,b1=guard_hand(u,np.stack([np.broadcast_to(p,v.shape)[sl] for p in points],1),
                        full_e[sl],np.broadcast_to(origin-neck,v.shape)[sl,None,:],np.broadcast_to(chest,(len(t),4))[sl],
                        width,surface,padding,max_angle,lambda u,n=False,fore=None:score(u,n,sl,fore))
                    v[start:end]=u[keep];d[start:end]=delta[keep]
                    hb.append(b0[keep]);ha.append(b1[keep])
                after=score(v,False,slice(None),rot(turn(d),full_w-full_e))[0]
                remain=np.flatnonzero(np.concatenate(ha)>width*.005)
                log.append('%s手胸前代理碰撞帧 %d → %d（总计 %d 帧）'%(side,(np.concatenate(hb)>width*.005).sum(),len(remain),len(t)))
                if len(remain):log.append('复查 '+side+'手 '+', '.join(map(str,remain[:24]))+(' …' if len(remain)>24 else ''))
                if norm(d).max()>1e-6:
                    _,ew,el=fk(elbow)
                    new=np.zeros(len(t),bone)
                    new['f0']=encode(elbow);new['f1']=t
                    new['f2']=sample(np.sort(a[tracks[elbow]],order='f1'),t)[0]
                    new['f3']=unit(mul(el,turn(rot(ew*[-1,-1,-1,1],d))))
                    curve=[20]*8+[107]*8
                    new['f4']=sum([curve[j:]+[0]*j for j in range(4)],[])
                    a=np.concatenate([a,new]);a['f0'][tracks[elbow]]=b''
            else:log.append('复查 '+side+'手缺少标准指骨或肘轨道，跳过胸前检测')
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



def bake_twist(a,model,log):
    """Bypass incompatible fixed-axis twists on upper arm and forearm chains."""
    bones=model.bones
    ids={b[0]:i for i,b in enumerate(bones)}
    for side,chain in ((s,c) for s in '左右' for c in (('腕','腕捩','ひじ'),('ひじ','手捩','手首'))):
        names=[side+k for k in chain]
        if not all(k in ids for k in names):continue
        e,j,w=[ids[k] for k in names]
        if j not in model.fixed_axes or bones[j][1]!=e or bones[w][1]!=j:continue
        if (bones[e][5]|bones[w][5])&1024:continue
        axis=unit(np.array(model.fixed_axes[j],float))
        if not np.isfinite(axis).all() or norm(axis)<.99:continue
        masks=[a['f0']==encode(k) for k in names]
        keys=[np.sort(a[mask],order='f1') for mask in masks]
        if not all(len(k) for k in keys):continue
        active=keys[1]['f3'][:,:3].astype(float)
        # Only intervene on gross axis conflicts, never for a reversed parallel axis.
        mismatch=norm(np.cross(active,axis))
        if mismatch.max()<.08:continue
        n=max(int(k['f1'][-1]) for k in keys)+1
        if n>100001 or len(a)+3*n>2000000 or any(np.any(np.diff(k['f1'])==0) for k in keys):
            log.append(names[1]+' 固定轴冲突，轨道过长或重帧，跳过烘焙');continue
        if any(np.any(abs(k['f2'])>1e-5) for k in keys[1:]):continue
        # Animated grant sources would need their own inverse solve.
        if any(np.any(abs(a['f3'][a['f0']==bones[src][0].encode('cp932','replace'),:3])>1e-3)
               for dst,src,_,flags,_ in model.grants if dst in (e,j,w) and 0<=src<len(bones) and flags&256):continue
        t=np.arange(n)
        (pe,qe),(pj,qj),(pw,qw)=[sample(k,t) for k in keys]
        E,J,W=[np.array(bones[i][2:5]) for i in (e,j,w)]
        if norm(W-E)<1e-5:continue
        # Aim the segment at the original child, retaining its roll. The child
        # absorbs the inverse correction, preserving world-space finger rotations.
        u=unit(rot(qj,W-E))
        v=unit(J-E+rot(qj,W-J))
        swing=np.column_stack((np.cross(u,v),1+(u*v).sum(1)))
        if norm(swing).min()<1e-5:continue
        delta=mul(unit(swing),qj)
        result=[]
        for name,pos,q in zip(names,(pe,pj,pw),(mul(qe,delta),np.tile([0.,0.,0.,1.],(n,1)),mul(delta*[-1,-1,-1,1],mul(qj,qw)))):
            block=np.zeros(n,bone)
            block['f0']=encode(name);block['f1']=t;block['f2']=pos;block['f3']=unit(q)
            curve=[20]*8+[107]*8
            block['f4']=sum([curve[i:]+[0]*i for i in range(4)],[])
            result.append(block)
        a=np.concatenate([a[~np.logical_or.reduce(masks)],*result])
        log.append('%s 固定轴不兼容，已将扭转烘焙至%s和%s（%d 帧）'%(names[1],names[0],names[2],n))
    return a
