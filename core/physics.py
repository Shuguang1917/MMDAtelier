"""Offline preview. Keep the simulated tracks out of exported VMDs."""
from pathlib import Path
import struct, subprocess
from functools import lru_cache
import numpy as np
from engine import rot, mul, unit, bone
from rigpose import Pose, INVERSE

@lru_cache(maxsize=1,typed=True)
def simulate(model,motion,steps=2,warmup=6,gravity=9.8,floor=True):
    if type(steps) is not int or steps not in (1,2,4) or type(warmup) is not int or not 0<=warmup<=60:
        raise ValueError('物理步数或预热帧数无效')
    if type(floor) is not bool:raise ValueError('地面开关无效')
    if type(gravity) not in (int,float) or not 0<=gravity<=30:
        raise ValueError('物理重力无效')
    frames=motion.end+1
    n=model.rigid or 0
    if not n:raise ValueError('模型没有刚体')
    if n>512 or model.joint>1024 or frames>3601 or n*frames>500000 or len(model.bones)>4096:
        raise ValueError('超出物理预览预算，建议先截取短片段')
    data=model.data; i=model.physics_offset
    def get(fmt):
        nonlocal i
        values=struct.unpack_from('<'+fmt,data,i);i+=struct.calcsize('<'+fmt)
        return values
    def names():
        nonlocal i
        for _ in range(2):
            length=get('I')[0];i+=length
            if i>len(data):raise ValueError('物理名称越界')
    ix={1:'b',2:'h',4:'i'}
    ids=[];bodies=[];dynamic={}
    bones=model.bones
    xyz=np.array([b[2:5] for b in bones],float)
    for r in range(n):
        names()
        bid,*row=get(ix[model.ids[5]]+'BHB14fB')
        if not -1<=bid<len(bones) or row[0]>15 or row[2]>2 or row[17]>2:raise ValueError('刚体参数无效')
        if not np.isfinite(row).all() or max(map(abs,row))>100000:raise ValueError('刚体参数越界')
        row[3:6]=np.clip(row[3:6],.0001,1000).tolist()
        row[12]=max(0,row[12])
        if bid>=0 and row[17] and row[12]>0:dynamic[bid]=(r,row[17])
        ids.append(bid);bodies.append(row+([0.,0.,0.] if bid<0 else xyz[bid].tolist()))
    joints=[]
    if get('I')[0]!=model.joint:raise ValueError('关节数据错误')
    for _ in range(model.joint):
        names()
        kind,a,b,*params=get('B'+ix[model.ids[7]]*2+'24f')
        if kind!=0:raise ValueError('目前仅支持 PMX 弹簧六自由度关节')
        if a==b or not (0<=a<n and 0<=b<n):continue
        if not np.isfinite(params).all() or max(map(abs,params))>100000:raise ValueError('关节参数越界')
        for k in range(6):
            lo=6+k%3+6*(k//3)
            if params[lo]==params[lo+3]:params[18+k]=0.
        joints.append([a,b]+params)
    if not dynamic:raise ValueError('没有受物理驱动的骨骼')
    # Pin the highest parent in detached chains instead of letting an entire
    # accessory free-fall through the scene in a model-only preview.
    graph=[set() for _ in bodies]
    for a,b,*_ in joints:graph[a].add(b);graph[b].add(a)
    todo=set(range(n))
    while todo:
        group=set();pending=[todo.pop()]
        while pending:
            j=pending.pop();group.add(j)
            pending.extend(graph[j]&todo);todo-=graph[j]
        if any(bodies[j][17]!=1 or not bodies[j][12] for j in group):continue
        roots=[j for j in sorted(group) if ids[j]>=0 and bones[ids[j]][1] not in {ids[x] for x in group}]
        if roots:
            j=roots[0];bodies[j][17]=0;dynamic.pop(ids[j],None)
    if not dynamic:raise ValueError('没有与骨骼关联的动态刚体')
    pose=Pose(model,motion,ids,frames)
    fk=pose.world
    t=pose.time
    # A linked accessory need not be adjacent to its driven ancestor in PMX.
    def parent_driver(k):
        if k<0:return -1
        parent=bones[k][1]
        for _ in range(148):
            if parent==-1:return -1
            if not 0<=parent<len(bones):break
            if parent in dynamic:return dynamic[parent][0]
            parent=bones[parent][1]
        raise ValueError('刚体父骨骼层级无效')
    for body,k in zip(bodies,ids):body.append(parent_driver(k))
    poses=np.empty((frames,n,7),'<f4')
    for j,k in enumerate(ids):poses[:,j,:3],poses[:,j,3:]=fk(k)
    if not np.isfinite(poses).all() or abs(poses).max()>1e5:raise ValueError('姿态异常')
    # A long 30 Hz step can drive a small accessory more than half its
    # radius under gravity alone. Use two cheaper half-steps for that case.
    def radius(b):
        return min(b[3:6]) if b[2]==1 else b[3]
    split=steps==1 and any(b[17] and b[12]>0 and radius(b)<2*10*gravity/(30*30) for b in bodies)
    flags=int(floor)|(int(split)<<1)
    payload=struct.pack('<7if',0x41323735,n,len(joints),frames,steps,warmup,flags,gravity)+np.asarray(bodies,'<f4').tobytes()+np.asarray(joints,'<f4').tobytes()+poses.tobytes()
    worker=Path(__file__).with_name('physics275.exe')
    try:
        res=subprocess.run([str(worker)],input=payload,capture_output=True,timeout=20,creationflags=subprocess.CREATE_NO_WINDOW)
    except (OSError,subprocess.TimeoutExpired) as e:raise ValueError('物理进程不可用或超时') from e
    if res.returncode or len(res.stdout)!=poses.nbytes:raise ValueError('物理计算未完成')
    result=np.frombuffer(res.stdout,'<f4').reshape(poses.shape)
    # Drop unstable chains for the whole clip to avoid one-frame snapping.
    drift=np.max(abs(result[:,:,:3]-poses[:,:,:3]),axis=(0,2))
    finite=np.isfinite(result).all(axis=(0,2))
    qerr=np.max(abs(np.linalg.norm(result[:,:,3:],axis=2)-1),axis=0)
    failed={k for k,(r,_) in dynamic.items() if drift[r]>12 or not finite[r] or qerr[r]>.005}
    while True:
        children={k for k,(r,_) in dynamic.items() if bodies[r][-1]>=0 and ids[bodies[r][-1]] in failed}-failed
        if not children:break
        failed.update(children)
    for k in failed:dynamic.pop(k)
    if not dynamic:raise ValueError('物理计算发散，已恢复原动作')
    # Compute local deltas in the post-physics parent space, including static
    # intermediate bones. This prevents applying the parent rotation twice.
    solved={}
    def world(i):
        if i in solved:return solved[i]
        if i in dynamic:
            r,_=dynamic[i]
            value=(result[:,r,:3],result[:,r,3:])
        elif i<0 or parent_driver(i)<0:value=fk(i)
        else:
            p,q=world(bones[i][1])
            off,turn=pose.read(i)
            value=(p+rot(q,pose.bind[i]+off),unit(mul(q,turn)))
        solved[i]=value
        return value
    # VMD's 15-byte CP932 name field is insufficient for many PMX accessories.
    # Send an explicit PMX bone index in preview metadata. A private alias only
    # groups the samples in memory and is never part of an exported VMD.
    blocks=[];by_id={}
    first={b[0]:i for i,b in reversed(list(enumerate(bones)))}
    reserved={bytes(k) for k in np.unique(motion.bones['f0'])}
    reserved.update(name.encode('cp932','replace') for name in first)
    alias=0
    for k,(r,mode) in dynamic.items():
        name,parent=bones[k][:2]
        raw=name.encode('cp932','replace')
        if not raw or b'\0' in raw or len(raw)>15 or raw.decode('cp932')!=name or first[name]!=k:
            while True:
                raw=b'\x01P'+str(alias).encode('ascii');alias+=1
                if raw not in reserved:break
        by_id[raw]=(name,k)
        p,q=world(parent)
        inv=q*INVERSE
        keys=np.zeros(frames,bone)
        keys['f0']=raw;keys['f1']=t
        if mode==1:
            keys['f2']=rot(inv,result[:,r,:3]-p)-xyz[k]+(xyz[parent] if parent>=0 else 0)
        else:
            keys['f2']=pose.read(k)[0]
        keys['f3']=unit(mul(inv,result[:,r,3:]))
        keys['f4'][:,:16]=[20]*8+[107]*8
        blocks.append(keys)
    if not blocks:raise ValueError('没有可匹配的物理骨骼')
    v=motion.copy()
    v.preview_ids=by_id
    v.split_fast=split
    v.arr[0]=np.concatenate([motion.bones[~np.isin(motion.bones['f0'],list(by_id))],*blocks])
    return v,len(blocks),len(failed)
