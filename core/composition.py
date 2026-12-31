"""Reference framing measurements and bounded screen-space compensation at MMD 30 fps."""
from pathlib import Path
import numpy as np
from common import bounded, Output, table
from framing import anchors, bake
import pmxio, vmdio

def aspect(cfg):
    allowed={'16:9':16/9,'9:16':9/16,'4:3':4/3,'1:1':1.,'2.35:1':2.35}
    return allowed.get(cfg.get('aspect'),16/9)

def basis(c):
    # Columns of Ry(yaw) Rx(pitch) Rz(-roll), reflected back into the PMX coordinate system.
    x,y,z=c['f3'].astype(float).T
    sx,cx,sy,cy,sz,cz=np.sin(x),np.cos(x),np.sin(y),np.cos(y),-np.sin(z),np.cos(z)
    right=np.column_stack([cy*cz+sy*sx*sz,cx*sz,sy*cz-cy*sx*sz])
    up=np.column_stack([-cy*sz+sy*sx*cz,cx*cz,-sy*sz-cy*sx*cz])
    back=np.column_stack([sy*cx,-sx,-cy*cx])
    return right,up,back

def positions(c,points,ratio):
    right,up,back=basis(c)
    d=points-c['f2']
    depth=-c['f1'].astype(float)-(d*back).sum(1)
    fov=vmdio.angles(c).astype(float)
    height=2*np.maximum(depth,.0001)*np.tan(np.deg2rad(np.clip(fov,1,175))*.5)
    xy=np.column_stack([.5+(d*right).sum(1)/(height*ratio),.5-(d*up).sum(1)/height])
    valid=(depth>.01)&(fov>=1)&(fov<176)&(vmdio.view(c)[:,60]==0)&(c['f1']<0)
    inside=valid&(xy>=0).all(1)&(xy<=1).all(1)
    return xy,valid,inside,height

def anchor_num(cfg):
    return {'eyes':0,'chest':1,'waist':2}.get(cfg.get('focus'),0)

def lock(c,old,src,sp,target,tp,motion,new_motion,cfg,log):
    strength=bounded(cfg.get('lock',0),0,1,'屏幕位置补偿')
    if not strength:return
    cap=bounded(cfg.get('lockMax',.12),.005,.50,'补偿上限')
    t=c['f0'].astype(float);i=anchor_num(cfg)
    a=anchors(src,sp,motion,t)[i];b=anchors(target,tp,new_motion,t)[i]
    ratio=aspect(cfg)
    xy,_,ref,_=positions(old,a,ratio)
    now,ok,_,height=positions(c,b,ratio)
    valid=ref&ok
    diff=(now-xy)*np.array([[ratio,-1.]])
    lengths=np.linalg.norm(diff,axis=1)
    # Avoid forcing a deliberately cropped source into the picture. Avoid single-key jumps at the edge.
    weight=np.clip(np.minimum(xy,1-xy).min(1)/.06,0,1)
    weight=weight**2*(3-2*weight)
    diff*=np.where(valid,strength*weight*np.minimum(1,cap/np.maximum(lengths,1.e-9)),0)[:,None]
    r,u,_=basis(c)
    c['f2']+=(r*diff[:,0,None]+u*diff[:,1,None])*height[:,None]
    log.append('屏幕位置补偿 · %s，强度 %.0f%%，上限为画面高度的 %.1f%%，可测 %d / %d 个记录'%(
        ['双眼中点','肩部中点','髋部中点'][i],strength*100,cap*100,valid.sum(),len(valid)))

def shot_adjust(c,cfg,log):
    params=cfg.get('shots',[])
    if not params:return
    if not isinstance(params,list) or len(params)>2048:raise ValueError('分镜微调条目过多')
    used=np.zeros(len(c),bool);ratio=aspect(cfg)
    for a in params:
        lo=bounded(a['from'],0,4294967295,'分镜起点',True)
        hi=bounded(a['to'],lo,4294967295,'分镜终点',True)
        mask=(c['f0']>=lo)&(c['f0']<=hi)
        if not mask.any():raise ValueError(f'分镜 {lo}–{hi} 范围内无记录，请核对镜头或改为逐帧')
        if used[mask].any():raise ValueError(f'分镜 {lo}–{hi} 与其他微调重叠，请检查分镜表')
        used|=mask
        q=c[mask].copy()
        zoom=bounded(a.get('zoom',1),.25,4,'分镜距离')
        dx=bounded(a.get('x',0),-60,60,'水平构图')
        dy=bounded(a.get('y',0),-60,60,'垂直构图')
        roll=bounded(a.get('roll',0),-180,180,'滚转')
        angle=bounded(a.get('fov',0),-160,160,'视角',True)
        q['f1']*=zoom
        if roll:q['f3'][:,2]+=np.deg2rad(roll)
        if angle:vmdio.set_angles(q,(vmdio.angles(q).astype(float)+angle).clip(1,175))
        r,u,_=basis(q)
        span=2*np.abs(q['f1'])*np.tan(np.deg2rad(vmdio.angles(q).astype(float).clip(1,175))*.5)
        q['f2']-=(r*(dx*ratio/100)+u*(dy/100))*span[:,None]
        c[mask]=q
        log.append(f'分镜 {lo}–{hi}，距离 {zoom:.3f}×，主体右移 {dx:g}%，上移 {dy:g}%，滚转 {roll:g}°，视角 {angle:+d}°')

def audit(args,export=False):
    import fit
    cfg=args.get('params') or {}
    if cfg.get('kind')=='motion':raise ValueError("请切换到「仅镜头」或「联动导出」")
    if not args.get('source'):raise ValueError('请提供原镜头使用的参考模型，才能测量构图偏差。')
    stats,c,m,old=fit.retarget(args)
    if not len(old):raise ValueError('未提供镜头')
    end=max(int(old['f0'].max()),int(c.camera['f0'].max()))
    before=bake(old,end);after=bake(c.camera,end)
    if len(before)!=len(after):raise ValueError('相机采样范围不同，无法比较')
    t=before['f0'].astype(float)
    src,sp=pmxio.load(args['source']).skeleton()
    target,tp=pmxio.load(args['target']).skeleton()
    original=vmdio.load(args['motion']).bones if args.get('motion') else None
    new=m.bones if m is not None else None
    focus=anchor_num(cfg);ratio=aspect(cfg)
    ref=anchors(src,sp,original,t)[focus]
    tgt=anchors(target,tp,new,t)[focus]
    refxy,_,inside,_=positions(before,ref,ratio)
    oldxy,ok1,vis1,_=positions(before,tgt,ratio)
    newxy,ok2,vis2,_=positions(after,tgt,ratio)
    measure=inside&ok1&ok2
    scale=np.array([[ratio,1.]])*100
    err1=np.linalg.norm((oldxy-refxy)*scale,axis=1)
    err2=np.linalg.norm((newxy-refxy)*scale,axis=1)
    shots=vmdio.shots(old)
    if len(shots)>5000:raise ValueError('切镜数量过多，请先检查镜头是否带有异常帧')
    def evaluate(a,b,index=0):
        s=slice(a,b);valid=measure[s];cases=inside[s]
        before=err1[s][valid];after=err2[s][valid]
        count=int(cases.sum());n=len(after)
        lost1=int((cases&~vis1[s]).sum());lost2=int((cases&~vis2[s]).sum())
        mean=lambda x:round(float(x.mean()),3) if n else None
        diff=np.where(cases&~vis2[s],1e9,np.where(valid,err2[s],-1))
        worst=int(a+np.argmax(diff))
        return dict(index=index,start=int(t[a]),end=int(t[b-1]),visible=count,usable=n,
                    lostBefore=lost1,lostAfter=lost2,old=mean(before),new=mean(after),
                    p95=round(float(np.percentile(after,95)),3) if n else None,
                    peak=round(float(np.max(after)),3) if n else None,
                    jump=int(t[worst]),review=bool(lost2 or n and np.max(after)>8))
    rows=[]
    for j,shot in enumerate(shots):
        start=int(np.searchsorted(t,shot['start']))
        stop=int(np.searchsorted(t,shots[j+1]['start'])) if j+1<len(shots) else len(t)
        if start<stop:rows.append(evaluate(start,stop,j+1))
    summary=evaluate(0,len(t))
    label=['双眼中点','肩部中点','髋部中点'][focus]
    result=dict(summary=summary,rows=rows,anchor=label,frames=len(t),aspect=cfg.get('aspect','16:9'),
                static=not bool(args.get('motion')),need=sum(r['review'] for r in rows))
    if not export:
        if args.get('trace'):
            flags=inside.astype('u1')+2*(inside&~vis1).astype('u1')+4*(inside&~vis2).astype('u1')
            def series(err):
                return [float(x) if ok else None for x,ok in zip(np.round(err,3),measure)]
            result['trace']=dict(first=int(t[0]),before=series(err1),after=series(err2),flags=flags.tolist())
        return result
    o=Output(args.get('out'),'构图巡检_'+Path(args['target']).stem)
    with o as folder:
        names=['index','start','end','visible','usable','lostBefore','lostAfter','old','new','p95','peak','jump']
        (folder/'分镜巡检.csv').write_bytes(table(['分镜','起点','终点','参考在画内帧','平均可比帧','原出画','新出画','原平均偏差%','新平均偏差%','新P95%','新最大偏差%','复查帧'],[[r[k] for k in names] for r in rows]))
        def xy(arr,i):return [round(float(q),6) for q in arr[i]]
        (folder/'逐帧定位.csv').write_bytes(table(['帧','参考X','参考Y','适配前X','适配前Y','适配后X','适配后Y','原出画','新出画','原偏差%','新偏差%'],
           [[int(t[i]),*xy(refxy,i),*(xy(oldxy,i) if ok1[i] else ['','']),*(xy(newxy,i) if ok2[i] else ['','']),
             int(not vis1[i]),int(not vis2[i]),round(float(err1[i]),3) if measure[i] else '',round(float(err2[i]),3) if measure[i] else ''] for i in np.flatnonzero(inside)]))
        (folder/'读我.txt').write_text('以 '+label+' 为锚点，画幅 '+result['aspect']+'。只检查参考角色锚点在画内的透视帧。\n'
            'XY 从左上角开始，取值 0 到 1。误差除以画面高度，以百分比表示。平均值仅使用双方可投影的帧。\n'
            '未计算实际像素、遮挡、物理与 IK，引导复查而非判定成片。'+('本次按静止姿态估算。' if result['static'] else ''),'utf-8-sig')
    return o.result(**result)
