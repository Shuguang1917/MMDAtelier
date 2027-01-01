"""Generate private cache objects for the offline WebView viewport."""
import struct, math, json, time
from functools import lru_cache
from collections import OrderedDict
import numpy as np
import physics, pmxio, vmdio, fit, assets
from common import CACHE, DEMO, check_path, fingerprint, below, digest

def save(data,ext):
    name=digest(data)[:32]+ext
    dest=CACHE/name
    if not dest.is_file():dest.write_bytes(data)
    return name
def asjson(data):
    return save(json.dumps(data,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode(),'.json')

def morphs(model):
    vertex,index,delta=model.ids[2],model.ids[6],[]
    budget=6_000_000
    elements=[];groups=[]
    for nm,kind,_,n,off,_ in model.morphs:
        if kind not in (0,1) or n>budget:continue
        budget-=n
        dtype=np.dtype([('id','<u'+str(vertex)),('v','3<f4')]) if kind==1 else np.dtype([('id','<i'+str(index)),('v','<f4')])
        buf=np.frombuffer(model.data,dtype,n,offset=off)
        if not np.isfinite(buf['v']).all():continue
        if kind==1:
            buf=buf[buf['id']<model.nv]
            a=np.column_stack((buf['id'],buf['v'])).astype('<f4')
            a[:,3]*=-1
            elements.append(a.tobytes());delta.append([nm,len(a)])
        elif kind==0 and n<512:
            groups.append([nm,[[model.morphs[i][0],float(r)] for i,r in zip(buf['id'],buf['v']) if 0<=i<len(model.morphs)]])
    return dict(file=save(b''.join(elements),'.bin') if elements else None,entries=delta,groups=groups)

@lru_cache(maxsize=3)
def _paths(p,stamp,period):
    # Re-resolve on refresh, but avoid walking directory junctions every slider tick.
    model=pmxio.load(p)
    ids={r.tid for r in model.items if r.tex}
    ids.update(r.sphere for r in model.items if r.env in (1,2) and 0<=r.sphere<len(model.textures))
    ids.update(r.toon for r in model.items if 0<=r.toon<len(model.textures))
    if len(ids)>512:raise ValueError("主贴图过多，请使用骨架预览")
    return tuple((i,assets.rel_path(p,model.textures[i])) for i in sorted(ids))

def filesign(p):
    model=pmxio.load(p)
    paths=_paths(p,model.sha,int(time.monotonic()//8))
    items=[]
    for i,f in paths:
        try:items.append((i,f,fingerprint(f) if f else ''))
        except OSError:items.append((i,f,''))
    return model.sha,tuple(items)

def quality(args):
    q=args.get('quality')
    return q if q in ('lite','quality','skeleton') else 'auto'

def edge(n,q):
    default=1024 if n<=26 else 768 if n<=58 else 512 if n<=110 else 256
    if q=='lite':return min(384,default) if n<=48 else 256
    if q=='quality':return min(1024,default*2)
    return default

@lru_cache(maxsize=4)
def mesh(p,sign,q='auto',defer=False):
    m=pmxio.load(p)
    wire=q=='skeleton'
    if not m.bones or (not wire and not m.items):raise ValueError('模型不含骨骼或材质，无法显示')
    if len(m.bones)>15000:raise ValueError('模型骨骼过多，已跳过预览')
    for i in range(len(m.bones)):
        parent=i;seen=set()
        while 0<=parent<len(m.bones):
            if parent in seen or len(seen)>240:raise ValueError('父级骨骼存在循环或嵌套过深')
            seen.add(parent);parent=m.bones[parent][1]
    base=dict(bones=m.bones,ik=m.iks,grants=m.grants,head=m.info()['head'],colors=m.colors(),
              name=m.name,lumi=below(p,DEMO),quality=q,sha=m.sha)
    if wire:
        return asjson(dict(**base,file=None,nv=0,mats=[],wire=True,lost=0,
                      morph=dict(file=None,entries=[],groups=[])))
    n=len(sign[1])
    limit=edge(len({r.tid for r in m.items if r.tex}),q)
    if n>512 or len(m.items)>3000:raise ValueError("材质数过多，可改用骨架预览")
    files={}
    for tid,f,stamp in sign[1]:
        files[tid]=(assets.thumb_name if defer else assets.thumb)(f,limit) if stamp else ''
    mats=[dict(c=r.color,n=r.count,f=r.flags,tex=files.get(r.tid,''),name=r.name,tid=r.tid,
               sphere=files.get(r.sphere,'') if r.env in (1,2) else '',sid=r.sphere,env=r.env,
               shade=m.shading[j],shared=m.shared_toon[j],toon=files.get(r.toon,''),toonId=r.toon) for j,r in enumerate(m.items)]
    # Edge factors share the geometry request. Lite previews need neither the
    # buffer nor the second draw pass.
    geom=m.mesh()
    if q!='lite' and any(r.flags&16 for r in m.items):geom+=m.edge_scale()
    g=dict(**base,file=save(geom,'.bin'),nv=m.nv,indices=m.index_count,mats=mats,
           morph=morphs(m),lost=sum(not t for t in files.values()),edge=limit,
           deferred=defer,path=str(p) if defer else '')
    return asjson(g)

def texture_chunk(args):
    p=check_path(args.get('path'),'.pmx')
    m=pmxio.load(p)
    if m.sha!=args.get('sha'):raise ValueError('原模型已变化，请刷新预览')
    size=int(args.get('edge',0))
    if size not in (256,384,512,768,1024):raise ValueError('无效的预览尺寸')
    ids={int(i) for i in args.get('ids',[])[:6] if 0<=int(i)<len(m.textures)}
    return {str(i):assets.thumb(assets.rel_path(p,m.textures[i]),size) for i in sorted(ids)}

_camera_cache=OrderedDict()
def camera_blob(buf):
    # Only camera blobs created by this window are eligible for eviction.
    # Keep a small history for requests that overlap a camera update.
    name='cam_'+digest(buf)[:32]+'.bin'
    if name in _camera_cache:
        _camera_cache.move_to_end(name)
        if (CACHE/name).is_file():return name
    (CACHE/name).write_bytes(buf)
    _camera_cache[name]=len(buf)
    while len(_camera_cache)>8 and (len(_camera_cache)>48 or sum(_camera_cache.values())>32*1024**2):
        old,_=_camera_cache.popitem(last=False)
        try:(CACHE/old).unlink(missing_ok=True)
        except OSError:pass
    return name

def camdata(c):
    if c is None or not len(c):return None
    if len(c)>300000:raise ValueError("镜头记录超过预览上限")
    # Frame, distance, position, rotation, fov, orthographic, 6 cubic curves.
    c=c[np.argsort(c['f0'],kind='stable')]
    raw=vmdio.view(c)
    arr=np.column_stack([c['f0'],c['f1'],c['f2'],c['f3'],vmdio.angles(c),raw[:,60],raw[:,32:56]/127]).astype('<f4')
    return camera_blob(arr.tobytes())
@lru_cache(maxsize=6)
def environment(doc):
    """Lighting keys can be saved separately from the camera records."""
    def channel(a,fields):
        if not len(a) or len(a)>300000:return None
        a=a[np.argsort(a['f0'],kind='stable')]
        # Last key wins for a duplicate frame, just as in the timeline.
        a=a[np.r_[a['f0'][:-1]!=a['f0'][1:],True]]
        data=np.column_stack([a[k] for k in fields]).astype('<f4')
        return save(data.tobytes(),'.bin')
    return channel(doc.arr[3],('f0','f1','f2')),channel(doc.arr[4],('f0','f1'))

def surroundings(args):
    light=shadow=None
    for role in ('camera','motion'):
        if args.get(role) and (not light or not shadow):
            l,s=environment(vmdio.load(args[role]))
            light=light or l;shadow=shadow or s
    return dict(light=light,shadow=shadow)

def motion_data(m):
    if m is None:return None
    a=m.bones
    if len(a)>550000 or len(m.arr[1])>400000:raise ValueError('动作记录超过预览上限，仍可直接导出')
    order=np.lexsort((a['f1'],a['f0']));a=a[order]
    raw=np.column_stack([a['f1'],a['f2'],a['f3'],a['f4'][:,:16]/127]).astype('<f4')
    raw[:,3:6]*=-1
    names,counts=np.unique(a['f0'],return_counts=True)
    ids=getattr(m,'preview_ids',{})
    tracks=[[ids[k][0],int(c),ids[k][1]] if k in ids else [vmdio.text(k),int(c)] for k,c in zip(names,counts)]
    morph={}
    for name,t,v in m.arr[1]:morph.setdefault(vmdio.text(name),[]).append([int(t),float(v)])
    ikmap={};show=[]
    for t,blob in m.iks:
        show.append([int(t),int(blob[0])])
        for j in range(5,len(blob),21):
            ikmap.setdefault(vmdio.text(blob[j:j+20]),[]).append([int(t),int(blob[j+20])])
    for values in [*morph.values(),*ikmap.values(),show]:values.sort(key=lambda x:x[0])
    return asjson(dict(file=save(raw.tobytes(),'.bin') if len(raw) else None,tracks=tracks,morph=list(morph.items()),ik=list(ikmap.items()),show=show))

@lru_cache(maxsize=4)
def original_motion(path,stamp):
    return motion_data(vmdio.load(path))
def original(path):
    if not path:return None
    p=check_path(path,'.vmd');return original_motion(p,fingerprint(p))
def load_mesh(args):
    p=check_path(args['target'],'.pmx')
    q=quality(args)
    sig=(pmxio.load(p).sha,()) if q=='skeleton' else filesign(p)
    return mesh(p,sig,q,bool(args.get('deferTextures')))

@lru_cache(maxsize=1)
def adapted_motion(m):
    return motion_data(m)

def flush(args):
    physics.simulate.cache_clear();fit.clear_plan();adapted_motion.cache_clear()
    _paths.cache_clear();mesh.cache_clear()
    pmxio._open.cache_clear();vmdio._load.cache_clear()
    original_motion.cache_clear();environment.cache_clear()
    return True

def render(args):
    model=load_mesh(args)
    p=args.get('params') or {}
    base=original(args.get('motion'))
    orig=vmdio.load(args['camera']).camera if args.get('camera') else None
    env=surroundings(args) if quality(args)!='skeleton' else {}
    canfit=args.get('motion' if p.get('kind')=='motion' else 'camera')
    err=info=''
    stats=doc=None
    after=orig
    if canfit:
        try:
            stats,c,m,_=fit.retarget(args,reuse=True)
            if stats['kind']!='camera':doc=m
            if c:after=c.camera
        except (ValueError,TypeError) as exc:err=str(exc)
    # A motion can be inspected without supplying a camera or changing export
    # modes. Keep the actual export preconditions in fit.retarget unchanged.
    preview_motion=None
    if p.get('physics') and args.get('motion') and not err:
        try:
            if quality(args)=='skeleton':raise ValueError('骨架模式下停用物理')
            motion=doc or vmdio.load(args['motion'])
            steps=p.get('physicsSteps',2)
            simulated,count,failed=physics.simulate(pmxio.load(check_path(args['target'],'.pmx')),motion,
                steps,p.get('physicsWarmup',6),p.get('physicsGravity',9.8),p.get('physicsFloor',True))
            preview_motion=adapted_motion(simulated)
            substeps=' · 小刚体 2 子步' if simulated.split_fast else ''
            info=f'Bullet 2.75 · {steps*30} Hz{substeps} · {count} 根物理骨骼 · 仅预览'
            if failed:info+=f' · {failed} 根异常骨骼保留原动作'
            if stats:stats=dict(stats,log=stats['log']+[info])
            if failed:err=info
        except (ValueError,TypeError,struct.error,OverflowError) as exc:err='物理预览已跳过 · '+str(exc)
    if preview_motion is None:
        try:preview_motion=adapted_motion(doc) if doc is not None else base
        except (ValueError,TypeError) as exc:
            err=str(exc);stats=None;after=orig;preview_motion=base
    end=max([vmdio.load(args[k]).end for k in ['camera','motion'] if args.get(k)] or [0])
    return dict(**env,model=model,before=camdata(orig),after=camdata(after),motion=preview_motion,
                oldMotion=base,stats=stats,error=err,physicsInfo=info,end=max(end,stats['end'] if stats else 0))
