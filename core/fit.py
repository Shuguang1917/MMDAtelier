"""One camera/motion computation for live preview and byte-checked exports."""
from pathlib import Path
import copy, json
import numpy as np
from common import Output, bounded, safe_basename, table, check_path
import pmxio, vmdio
from engine import bake_twist, avoid, encode, chest_surface
from framing import adapt, bake
import composition

def number(a,key,default,lo,hi,title,integer=False):
    return bounded(a.get(key,default),lo,hi,title,integer)

def blend_smooth(c,original,window):
    if not window or len(c)<3:return
    centers=c['f2'].astype(float)-original['f2']
    distances=c['f1'].astype(float)-original['f1']
    d=np.column_stack((centers,distances))
    bounds=[0]+[s['start']-int(c[0]['f0']) for s in vmdio.shots(original)[1:]]+[len(c)]
    for i,j in zip(bounds,bounds[1:]):
        if j-i<3:continue
        s=d[i:j]
        # Smooth the correction only. Do not filter original camera moves across a cut.
        pad=np.pad(s,((window,window),(0,0)),mode='edge')
        acc=np.vstack([np.zeros((1,4)),pad.cumsum(axis=0)])
        k=2*window+1
        d[i:j]=(acc[k:]-acc[:-k])/k
    c['f2']=original['f2']+d[:,:3]
    c['f1']=original['f1']+d[:,3]

def _prepare(args):
    cfg=args.get('params') or {}
    kind=cfg.get('kind','camera')
    if kind not in ('camera','motion','both'):raise ValueError("请选择导出类型")
    use_cam=kind!='motion';use_motion=kind!='camera'
    target=check_path(args.get('target'),'.pmx')
    source=check_path(args['source'],'.pmx') if args.get('source') else None
    mode=number(cfg,'mode',1,0,2,'构图方式',True)
    pos,pa=pmxio.load(target).skeleton()
    h=float(pos['頭'][1])
    if source:src,sp=pmxio.load(source).skeleton()
    else:
        rh=number(cfg,'ref',15.5,.01,9999,'参考头骨高度')
        src,sp={k:v*rh/h for k,v in pos.items()},pa
    scale=h/float(src['頭'][1])
    if not .01<scale<100:raise ValueError('模型比例异常，请检查头骨高度')
    leg=scale
    if '左足' in src and '左足' in pos and src['左足'][1]>.001 and pos['左足'][1]>0:leg=float(pos['左足'][1]/src['左足'][1])
    log=['目标模型 '+str(target),'参考模型 '+(str(source) if source else '手填头骨高度'),
         '头骨 %.3f → %.3f  ·  身高比 %.4f  ·  腿长比 %.4f'%(src['頭'][1],h,scale,leg)]
    warnings=[]
    if not source:warnings.append('未提供参考模型，采用目标体型等比估算。')
    cam_path=args.get('camera') if use_cam else None
    if use_cam and not cam_path:raise ValueError("请选择镜头 VMD")
    if use_motion and not args.get('motion'):raise ValueError('请选择动作 VMD')
    motion=None;original=None;after=None
    if args.get('motion'):
        motion=vmdio.load(args['motion'])
        if use_motion:
            motion=motion.copy()
            # MMD checks the 20-byte CP932 field against the loaded PMX.
            name=pmxio.load(target).name
            try:
                label=vmdio.fixed(name,20)
                if vmdio.text(label)!=name:raise ValueError()
            except ValueError:
                warnings.append('目标名称无法无损写入 VMD 文件头，保留原标记。MMD 可能提示模型名不同。')
            else:
                motion.header=motion.header[:30]+label
        log.append('动作 '+str(args['motion']))
        original=motion.bones.copy() if use_motion else motion.bones
        if not len(original):raise ValueError("动作 VMD 不含骨骼帧")
        if use_motion:
            a=motion.bones
            stride=number(cfg,'stride',1,.1,5,'水平位移倍率')
            vertical=number(cfg,'vertical',1,.1,5,'垂直位移倍率')
            ground=number(cfg,'ground',0,-200,200,'根骨高度偏移')
            root=next((k for k in ('センター','全ての親','グルーブ') if np.any(a['f0']==encode(k))),None)
            for k in ('全ての親','センター','グルーブ','腰','左足ＩＫ','右足ＩＫ','左つま先ＩＫ','右つま先ＩＫ','左足IK','右足IK','左足IK親','右足IK親','左足ＩＫ親','右足ＩＫ親'):
                mask=a['f0']==encode(k)
                a['f2'][mask]*=[scale*stride,(scale if k=='全ての親' else leg)*vertical,scale*stride]
                if k==root:a['f2'][mask,1]+=ground
            if ground and not root:warnings.append("没有可调整高度的根骨或中心骨")
            missing=sorted(set(vmdio.text(k) for k in a['f0'])-set(pos))
            if missing:log.append('目标骨骼不匹配，保留原轨道 '+ '、'.join(missing))
            if cfg.get('collision',True):
                margin=number(cfg,'margin',0,-.15,.3,'避碰余量')
                surface=chest_surface(pmxio.load(target)) if cfg.get('hands',True) else None
                if surface is None and cfg.get('hands',True):warnings.append('躯干采样不足，已跳过胸前手指检测。')
                a=avoid(a,pos,pa,margin,log,number(cfg,'limit',22,1,60,'避碰角度'),number(cfg,'passes',12,1,40,'避碰迭代次数',True),cfg.get('refine',True),surface)
                warnings.append('避碰计数仅指近似检测，手指间、衣物和物理仍需复查。')
            motion.arr[0]=bake_twist(a,pmxio.load(target),log)
            log.append(f'水平倍率 {stride:g}，垂直倍率 {vertical:g}，中心偏移 {ground:g}')
        after=motion.bones
    elif use_cam and mode:warnings.append('未选择动作，按静态站姿估算。')
    camera=old=raw=c=None
    if cam_path:
        camera=vmdio.load(cam_path);old=camera.camera
        if not len(old):raise ValueError('镜头 VMD 不含相机帧')
        log.extend(['镜头 '+str(cam_path),['等比缩放','智能构图 / 原关键帧','智能构图 / 逐帧'][mode]])
        if np.any(vmdio.view(old)[:,60]!=0):warnings.append('含正交镜头，预览与实际 MMD 可能有差异。')
        if vmdio.duplicate_count(old,2):warnings.append('存在同帧镜头。可先用时间轴工具合并冲突。')
        focus=cfg.get('focus','auto')
        if focus not in ('auto','eyes','chest','waist'):raise ValueError('未知构图重心')
        mix=number(cfg,'mix',1,0,1,'局部补偿')
        raw=old if mode!=2 else bake(old,int(original['f1'].max()) if original is not None else 0)
        c=raw.copy()
        if mode:
            c=adapt(c,src,sp,pos,pa,original,after,scale,1,log,focus,mix)
            if mode==2:blend_smooth(c,raw,number(cfg,'smooth',0,0,15,'平滑半径',True))
        else:
            c['f1']*=scale;c['f2']*=scale
        if cfg.get('lock',0) and mode:
            if not source:warnings.append("无参考模型，跳过屏幕位置补偿。")
            else:composition.lock(c,raw,src,sp,pos,pa,original,after,cfg,log)
    return (kind,mode,pos,pa,h,src,scale,leg,log,warnings,motion,after,camera,old,raw,c)

# Retain only one immutable pre-adjustment pass. Export and audit never use this slot.
_post={'physics','physicsSteps','physicsWarmup','physicsGravity','physicsFloor','zoom','dx','dy','dz','roll','fov','range','from','to','fade','shots','simplify','tolerance'}
_last_plan=None
def _plan_key(args,cfg):
    stamps=[]
    for key in ('target','source','motion','camera'):
        name=args.get(key)
        if name:
            f=Path(name).expanduser()
            st=f.stat()
            stamps.append((str(f),st.st_size,st.st_mtime_ns,st.st_ctime_ns))
        else:stamps.append(None)
    return (stamps,json.dumps({k:v for k,v in cfg.items() if k not in _post},sort_keys=True,allow_nan=False))

def clear_plan():
    global _last_plan
    _last_plan=None
    chest_surface.cache_clear()

def retarget(args,reuse=False):
    global _last_plan
    cfg=args.get('params') or {}
    if reuse:
        key=_plan_key(args,cfg)
        if _last_plan is None or _last_plan[0]!=key:
            _last_plan=None
            _last_plan=(key,_prepare(args))
        plan=_last_plan[1]
    else:
        plan=_prepare(args)
    kind,mode,pos,pa,h,src,scale,leg,log,warnings,motion,after,camera,old,raw,c=plan
    log=log.copy();warnings=warnings.copy()
    rows=[];reduced=None
    if camera is not None:
        # Only the camera track changes. Never write into a cached VMD array.
        camera=copy.copy(camera)
        camera.arr=camera.arr.copy()
        c=c.copy()
        zoom=number(cfg,'zoom',1,.1,10,'镜头距离倍率')
        c['f1']*=zoom
        delta=[number(cfg,k,0,-1000,1000,'镜头偏移') for k in ('dx','dy','dz')]
        c['f2']+=delta
        roll=number(cfg,'roll',0,-180,180,'镜头滚转')
        if roll:c['f3'][:,2]+=np.deg2rad(roll)
        fov=number(cfg,'fov',0,-160,160,'视角偏移',True)
        if fov:vmdio.set_angles(c,np.clip(vmdio.angles(c).astype(float)+fov,1,179))
        if cfg.get('range',False):
            t=c['f0'].astype(float)
            lo=number(cfg,'from',0,0,4294967295,'区间起点',True)
            hi=number(cfg,'to',int(t.max()),lo,4294967295,'区间终点',True)
            if not np.any((t>=lo)&(t<=hi)):raise ValueError('选中区间没有可调整的关键帧，请选择逐帧模式或扩大区间')
            ramp=number(cfg,'fade',0,0,600,'过渡帧数',True)
            w=((t>=lo)&(t<=hi)).astype(float)
            if ramp:
                w*=np.clip(np.minimum(t-lo+1,hi-t+1)/(ramp+1),0,1)
            for k in ('f1','f2','f3'):
                keep=w<1; part=w[keep] if k=='f1' else w[keep,None]
                c[k][keep]=raw[k][keep]+(c[k][keep]-raw[k][keep])*part
            if fov:
                start_angle=vmdio.angles(raw).astype(float)
                vmdio.set_angles(c,np.rint(start_angle+w*(vmdio.angles(c)-start_angle)))
            warnings.append(f'只修改第 {lo}–{hi} 帧内的镜头记录，区间边界仍受插值影响。')
        composition.shot_adjust(c,cfg,log)
        if not all(np.isfinite(c[k]).all() for k in ('f1','f2','f3')):raise ValueError('镜头计算含异常值')
        if mode==2 and cfg.get('simplify',False):
            from reducecam import sparse
            c,reduced=sparse(c,old,pos,pa,after,cfg,log)
        camera.arr[2]=c
        rows=vmdio.shots(c)
        log.extend([f'距离倍率 {zoom:g}，XYZ 偏移 {delta}，视角 {fov:+d}°，滚转 {roll:+g}°',f'镜头关键帧 {len(old)} → {len(c)}，估计分镜 {len(rows)} 段'])
    stats=dict(reduced=reduced,scale=round(scale,5),leg=round(leg,5),height=round(h,4),ref=round(float(src['頭'][1]),4),
        end=max(camera.end if camera else 0,motion.end if motion else 0),keys=len(camera.camera) if camera else 0,
        shots=rows,sourceShots=vmdio.shots(old) if old is not None else [],notes=warnings,log=log,kind=kind)
    return stats,camera,motion,old

def export(args):
    stats,c,m,_=retarget(args)
    root=Output(args.get('out'),'适配_'+Path(args['target']).stem)
    with root as p:
        if c:
            (p/'镜头.vmd').write_bytes(c.checked())
            (p/'分镜表.csv').write_bytes(vmdio.shotfile(stats['shots']))
        if stats['kind']!='camera':(p/'动作.vmd').write_bytes(m.checked())
        (p/'检查报告.txt').write_text('\n'.join(stats['log']+['']+stats['notes']+['镜头请在相机模式加载，动作请在模型模式加载。']),'utf-8-sig')
    return root.result(stats=stats)
