"""Adaptive thinning of a retargeted dense VMD camera.

Keep every source time. Only the newly subdivided intervals use linear camera
interpolation. Compare the proposed file by resampling its serialized records
at 30 fps with the same sampler as the framing audit.
"""
import numpy as np
from common import bounded
from framing import anchors,bake
from composition import aspect, positions, anchor_num
from vmdio import view,angles

LINEAR=np.array([20,107,20,107]*6,dtype=np.uint8)

def sparse(full,source,pos,parent,motion,cfg,log):
    tolerance=bounded(cfg.get('tolerance',.5),.05,3,'精简容差')/100
    n=len(full)
    if not n:return full,None
    offset=int(full['f0'][0])
    frames=full['f0'].astype(np.int64)
    if not np.all(np.diff(frames)==1):raise ValueError('精简需要连续的逐帧镜头')
    ids=source['f0'].astype(np.int64)-offset
    keep=np.zeros(n,dtype=bool)
    keep[ids]=True
    keep[0]=keep[-1]=True
    orig=keep.copy();orig[-1]=n-1 in ids
    # Always retain both sides of every change in projection mode.
    ortho=view(full)[:,60]
    edges=np.flatnonzero(ortho[:-1]!=ortho[1:])
    keep[edges]=True;keep[edges+1]=True
    ratio=aspect(cfg)
    focus=anchors(pos,parent,motion,frames.astype(float))[anchor_num(cfg)]
    base,ok,inframe,_=positions(full,focus,ratio)
    tangent=np.tan(np.deg2rad(angles(full).astype(float).clip(1,175))*.5)
    span=np.maximum(.0001,np.abs(full['f1'])*2*tangent)
    visible=ok&(base>=-.2).all(1)&(base<=1.2).all(1)
    def measure(proposed):
        # A framing error in viewport heights, plus independent camera guards
        # to constrain orbits, offscreen framing, projection and focal changes.
        xy,valid,inside,_=positions(proposed,focus,ratio)
        projected=np.linalg.norm((xy-base)*[ratio,1.],axis=1)
        zoom=np.tan(np.deg2rad(angles(proposed).astype(float).clip(1,175))*.5)
        dev=np.maximum.reduce([
            np.where(visible,projected,0.),
            np.linalg.norm(full['f2']-proposed['f2'],axis=1)/span,
            np.abs(full['f1']-proposed['f1'])/span,
            np.linalg.norm(full['f3']-proposed['f3'],axis=1)*np.maximum(.5,.5/tangent),
            .5*np.abs(zoom/tangent-1.0),
            ((ok!=valid)|(inframe!=inside)|(ortho!=view(proposed)[:,60])).astype(float)
        ])
        if not np.isfinite(dev).all():raise ValueError('镜头数据异常，无法精简')
        return dev
    def write(idx):
        dest=full[idx].copy()
        # VMD interpolation is stored on each destination key, not the departure key.
        split=~orig[idx[1:]]|~orig[idx[:-1]]
        view(dest)[np.flatnonzero(split)+1,32:56]=LINEAR
        return dest
    # Refine independent intervals in parallel. Fallback retains the samples of any
    # remaining failing interval instead of relaxing the requested tolerance.
    for step in range(18):
        idx=np.flatnonzero(keep)
        dest=write(idx)
        restored=bake(dest,int(frames[-1]))
        err=measure(restored)
        if not (err>tolerance).any():break
        if (err[keep]>tolerance).any():raise ValueError('关键帧回读出现偏差，请关闭精简')
        maxima=np.maximum.reduceat(err,idx)
        fails=np.flatnonzero(maxima>tolerance)
        if step>=15:
            for j in fails:keep[idx[j]+1:idx[j+1]]=True
        else:
            for j in fails:
                lo,hi=idx[j],idx[j+1]
                pick=lo+int(np.argmax(err[lo:hi]))
                keep[pick]=True
    else:raise ValueError('精简后误差未收敛，请关闭精简')
    summary=dict(dense=n,keys=len(dest),original=len(ids),tolerance=round(tolerance*100,4),
                 error=round(float(err.max())*100,5),removed=n-len(dest))
    log.append('智能精简 %d → %d 帧，原始 %d 个时间点全部保留。容差 %.3f%%，30 fps 回读最大误差指标 %.5f%%。'%(
        n,len(dest),len(ids),tolerance*100,summary['error']))
    log.append('新增帧点分割的区间采用线性插值。误差指标取锚点投影、中心与距离偏移、视角和旋转近似误差的最大值。')
    return dest,summary
