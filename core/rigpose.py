"""Vectorized pose evaluation for the collision rig, in model coordinates.

The viewport evaluates the same order: local animation, inherited transforms,
CCD links, then the helper bones that depend on those links. No generated
samples from this module are ever written to a user's motion.
"""
import numpy as np
from engine import mul, rot, unit, sample, norm
from vmdio import text

IDENTITY=np.array([0.,0.,0.,1.])
INVERSE=np.array([-1.,-1.,-1.,1.])

def power(q,ratio):
    """Fractional rotation from identity, in the shortest hemisphere."""
    s=np.where(q[...,3:]<0,-q,q)
    if ratio==1:return s
    a=np.arctan2(norm(s[...,:3]),s[...,3:])*ratio
    return np.concatenate((unit(s[...,:3])*np.sin(a),np.cos(a)),axis=-1)

def constrained(q,limits):
    """Clamp equivalent XYZ angles in PMX coordinates, including knee hinges."""
    x,y,z,w=q.T
    mid=np.clip(2*(x*z+w*y),-1.,1.)
    singular=abs(mid)>.9999999
    a=np.where(singular,np.arctan2(2*(y*z+w*x),1-2*(x*x+z*z)),
               np.arctan2(2*(w*x-y*z),1-2*(x*x+y*y)))
    b=np.arcsin(mid)
    c=np.where(singular,0.,np.arctan2(2*(w*z-x*y),1-2*(y*y+z*z)))
    euler=np.clip(np.array([a,b,c]).T,limits[:3],limits[3:])*.5
    sx,sy,sz=np.sin(euler).T
    cx,cy,cz=np.cos(euler).T
    return np.column_stack([sx*cy*cz+cx*sy*sz,cx*sy*cz-sx*cy*sz,
                            cx*cy*sz+sx*sy*cz,cx*cy*cz-sx*sy*sz])

def switches(motion,frames):
    flags={}
    for f,blob in sorted(motion.iks,key=lambda item:item[0]):
        if f>=frames:continue
        for offset in range(5,len(blob),21):
            k=text(blob[offset:offset+20])
            if k not in flags:flags[k]=np.ones(frames,dtype=bool)
            flags[k][f:]=bool(blob[offset+20])
    return flags

class Pose:
    def __init__(self,model,motion,body_ids,frames):
        self.model=model
        self.bones=bones=model.bones
        self.xyz=xyz=np.asarray([b[2:5] for b in bones],float)
        self.frames=frames
        self.time=np.arange(frames)
        self.local={}
        self.bind={}
        self.children={}
        self.cache={-1:(np.zeros(3),IDENTITY)}
        self.tracks={}
        self.act=switches(motion,frames)
        self.motion=motion
        self.work=0
        for i,k in enumerate(motion.bones['f0']):
            self.tracks.setdefault(text(k),[]).append(i)
        self.first={b[0]:i for i,b in reversed(list(enumerate(bones)))}
        for i,b in enumerate(bones):
            parent=int(b[1])
            self.bind[i]=xyz[i]-(xyz[parent] if 0<=parent<len(bones) else 0.)
            self.children.setdefault(parent,[]).append(i)
        # Keep only IK chains and grant sources capable of affecting a body.
        needed={k for k in body_ids if k>=0}
        valid=lambda i:0<=i<len(bones)
        grants=sorted([g for g in model.grants if valid(g[0]) and valid(g[1]) and
                       np.isfinite(g[2]) and abs(g[2])<10 and g[3]&768],key=lambda g:g[4])
        iks=[g for g in model.iks if valid(g[0]) and valid(g[1]) and len(g[4])<=24
             and all(valid(j) for j,_ in g[4])][:64]
        for _ in range(256):
            prev=len(needed)
            needed.update([bones[j][1] for j in needed if valid(bones[j][1])])
            needed.update(src for i,src,*_ in grants if i in needed)
            for target,end,_,_,links in iks:
                if any(j in needed for j,_ in links):
                    needed.update([target,end]);needed.update(j for j,_ in links)
            if len(needed)==prev:break
        else:raise ValueError('物理骨骼依赖过深')
        if len(needed)*frames>1_800_000:raise ValueError('物理采样量超过上限')
        iks=[ik for ik in iks if any(j in needed for j,_ in ik[4])]
        ready={j:i for i,g in enumerate(iks) for j,_ in g[4]}
        post=[[] for _ in iks]
        for g in grants:
            i,src=g[:2]
            if i not in needed:continue
            if src in ready:
                n=ready[src];post[n].append(g)
                ready[i]=max(n,ready.get(i,-1))
            else:self.grant(g)
        for g,after in zip(iks,post):
            self.solve(*g)
            for item in after:self.grant(item)

    def read(self,i):
        if i not in self.local:
            name=self.bones[i][0]
            if name in self.tracks and self.first[name]==i:
                keys=np.sort(self.motion.bones[self.tracks[name]],order='f1')
                p,q=sample(keys,self.time)
                q=np.where(norm(q)>1.e-7,q,IDENTITY)
            else:
                p=np.zeros(3)
                q=IDENTITY
            self.local[i]=(p,q)
        return self.local[i]

    def store(self,i,p,q):
        self.local[i]=(p,q)
        dirty=[i]
        while dirty:
            k=dirty.pop()
            if k in self.cache:
                self.cache.pop(k)
                dirty.extend(self.children.get(k,()))

    def world(self,i,depth=0):
        if i in self.cache:return self.cache[i]
        if depth>146 or not 0<=i<len(self.bones):raise ValueError('物理骨骼层级无效')
        p,q=self.world(self.bones[i][1],depth+1)
        dp,dq=self.read(i)
        value=(p+rot(q,self.bind[i]+dp),unit(mul(q,dq)))
        self.cache[i]=value
        return value

    def grant(self,g):
        i,src,ratio,flags,_=g
        u,r=self.read(src)
        p,q=self.read(i)
        if flags&512:p=p+ratio*u
        if flags&256:q=unit(mul(q,power(r,ratio)))
        self.store(i,p,q)

    def solve(self,target,end,count,limit,links):
        if not np.isfinite(limit) or limit<0:raise ValueError('IK 约束异常')
        active=self.act.get(self.bones[target][0])
        if active is not None and not active.any():return
        goal=self.world(target)[0]
        # Same iteration cap as the interactive solver. Per-frame masks retain
        # VMD IK on/off events without splitting the clip.
        for _ in range(max(1,min(count,12))):
            moved=False
            for i,bounds in links:
                self.work+=self.frames
                if self.work>1_600_000:raise ValueError('物理 IK 计算量超过上限')
                pivot,q=self.world(i);inv=q*INVERSE
                tip=self.world(end)[0]
                u=unit(rot(inv,tip-pivot));v=unit(rot(inv,goal-pivot))
                c=np.clip((u*v).sum(-1),-1,1)
                axis=np.cross(u,v)
                on=(c<1.-5e-11)&(norm(axis)[...,0]>1e-10)
                if active is not None:on=on&active
                if not np.any(on):continue
                half=np.minimum(np.arccos(c),limit)*.5
                qd=np.concatenate([unit(axis)*np.sin(half)[...,None],np.cos(half)[...,None]],axis=-1)
                p,l=self.read(i)
                turn=unit(mul(l,qd))
                if bounds:
                    if not np.isfinite(bounds).all():raise ValueError('IK 限位无效')
                    turn=constrained(turn.reshape(-1,4),bounds)
                self.store(i,p,np.where(on[...,None],turn,l))
                moved=True
            if not moved:break
