"""MMD VMD 0002 track transformations, keeping nonselected binary sections intact."""
import struct as st
import numpy as np
from pathlib import Path
from functools import lru_cache
from common import check_path, fingerprint, table, Output, bounded, safe_basename
from engine import bone,cam
from framing import bake

MORPH=np.dtype('S15,<u4,<f4')
LIGHT=np.dtype('<u4,3<f4,3<f4')
SHADOW=np.dtype('<u4,u1,<f4')
TYPES=[bone,MORPH,cam,LIGHT,SHADOW]
KEYS=['bone','morph','camera','light','shadow','ik']
LABELS=['骨骼','表情','镜头','灯光','阴影','显示与 IK']
HEADER=b'Vocaloid Motion Data 0002'.ljust(30,b'\0')
CAMERA='カメラ・照明'.encode('cp932').ljust(20,b'\0')
def text(b):return bytes(b).split(b'\0')[0].decode('cp932','ignore')
def fixed(s,size=15):
    raw=s.encode('cp932','strict')
    if len(raw)>size or '\0' in s or not s:raise ValueError(f'名称不能超过 {size} 字节，且不能为空 · {s}')
    return raw.ljust(size,b'\0')
def split_times(t):
    return [int(t.min()),int(t.max())] if len(t) else [None,None]
def view(c):return c.view('u1').reshape(-1,61)
def angles(c):return view(c)[:,56:60].copy().view('<u4').ravel()
def set_angles(c,vals):
    view(c)[:,56:60]=np.asarray(vals,dtype='<u4').reshape(-1).view('u1').reshape(-1,4)
def duplicate_count(a,i):
    if not len(a):return 0
    if i<2:return len(a)-len(set(zip(a['f0'],a['f1'])))
    if i==5:return len(a)-len(set(f for f,_ in a))
    return len(a)-len(np.unique(a['f0']))
def stamp_name(s):
    raw=s.encode('cp932','replace')[:15]
    return raw.decode('cp932','ignore')

class Vmd:
    def __init__(self,data=None,name=''):
        self.header=HEADER+(CAMERA if name=='@cam' else fixed(name,20) if name else bytes(20))
        self.arr=[np.empty(0,t) for t in TYPES]
        self.iks=[];self.tail=b'';self.sections=6
        if data is None:return
        if len(data)<54 or not data.startswith(HEADER.rstrip(b'\0')):raise ValueError('需要 VMD 0002 格式')
        self.header=data[:50];self.sections=0
        pos=50
        def take(n):
            nonlocal pos
            if n<0 or pos+n>len(data):raise ValueError('VMD 数据截断或帧数异常')
            pos+=n
            return data[pos-n:pos]
        def num():return st.unpack('<I',take(4))[0]
        for j,fmt in enumerate(TYPES):
            if pos==len(data):return
            n=num()
            if n>2_000_000:raise ValueError('单轨帧记录过多')
            a=np.frombuffer(take(fmt.itemsize*n),fmt)
            for k in a.dtype.names:
                if a[k].dtype.kind=='f' and not np.isfinite(a[k]).all():raise ValueError(LABELS[j]+'存在异常数值')
            self.arr[j]=a;self.sections=j+1
        if pos==len(data):return
        n=num()
        if n>1000000:raise ValueError('显示与 IK 记录数异常')
        for _ in range(n):
            f=num();start=pos;take(1);count=num();take(count*21)
            self.iks.append((f,data[start:pos]))
        self.sections=6;self.tail=data[pos:]

    @property
    def name(self):return text(self.header[30:])
    @property
    def bones(self):return self.arr[0]
    @property
    def camera(self):return self.arr[2]
    @property
    def end(self):return max([0]+[int(t.max()) for t in self.times() if len(t)])
    def times(self):return [self.arr[i]['f1' if i<2 else 'f0'] for i in range(5)]+[np.array([f for f,_ in self.iks],dtype='<u4')]
    def copy(self):
        v=Vmd()
        v.arr=[a.copy() for a in self.arr];v.header=self.header;v.iks=list(self.iks);v.tail=self.tail;v.sections=self.sections
        return v
    def bytes(self):
        result=[self.header]
        for a in self.arr[:self.sections]:
            result.extend([st.pack('<I',len(a)),a.tobytes()])
        if self.sections>=6:
            result.append(st.pack('<I',len(self.iks)))
            result.extend(st.pack('<I',f)+blob for f,blob in self.iks)
        result.append(self.tail)
        return b''.join(result)
    def info(self):
        tracks=[];times=self.times()
        for i,a in enumerate(self.arr+[self.iks]):
            start,end=split_times(times[i])
            if len(a):
                tracks.append(dict(id=KEYS[i],label=LABELS[i],count=len(a),first=start,last=end,dupes=duplicate_count(a,i),
                                   channels=len(set(a['f0'])) if i<2 else 1))
        return dict(name=self.name,end=self.end,tracks=tracks,tail=len(self.tail),total=sum(t['count'] for t in tracks))
    def checked(self):
        data=self.bytes()
        if Vmd(data).bytes()!=data:raise ValueError("导出 VMD 结构验证未通过")
        return data

@lru_cache(maxsize=4)
def _load(path,stamp):return Vmd(path.read_bytes())
def load(p):
    p=check_path(p,'.vmd',256)
    return _load(p,fingerprint(p))

def shots(c,threshold=1.0):
    if not len(c):return []
    if np.any(c['f0'][1:]<=c['f0'][:-1]):c=np.sort(c,order='f0')
    t=c['f0'].astype('i8');a=angles(c).astype(float)
    step=np.diff(t)
    d=np.linalg.norm(np.diff(c['f2'].astype(float),axis=0),axis=1)
    dz=np.abs(np.diff(c['f1'].astype(float)))
    dr=np.linalg.norm((np.diff(c['f3'].astype(float),axis=0)+np.pi)%(2*np.pi)-np.pi,axis=1)
    ratio=np.maximum(1.,np.minimum(abs(c['f1'][1:]),abs(c['f1'][:-1])))
    score=np.maximum.reduce([d/(.13*ratio),dz/(.16*ratio),dr/.23,np.abs(np.diff(a))/5])
    changes=(step<=1)&(score>=threshold)
    cuts=np.r_[0,np.where(changes)[0]+1,len(t)]
    rows=[]
    for j,(i,k) in enumerate(zip(cuts,cuts[1:])):
        last=int(t[k]-1 if k<len(t) else t[-1])
        rows.append(dict(index=j+1,start=int(t[i]),end=max(last,int(t[i])),keys=int(k-i),distance=round(float(c['f1'][i]),3),fov=int(a[i]),sec=round((max(last,int(t[i]))-int(t[i])+1)/30,3)))
    return rows
def shotfile(rows):
    return table(['镜头','起始帧','结束帧（含）','时长（秒）','关键帧数','起始距离','起始视角'],[[r[k] for k in ('index','start','end','sec','keys','distance','fov')] for r in rows])
def inspect(p,threshold=1):
    v=load(p);x=v.info()
    x['shots']=shots(v.camera,bounded(threshold,.1,8,'切镜阈值'))
    x['peaks']=[]
    for t in v.times():
        if len(t):
            hist=np.histogram(t,bins=128,range=(0,max(1,v.end+1)))[0];x['peaks'].append(hist.tolist())
        else:x['peaks'].append([])
    return x

def rename_side(raw,n=15):
    s=text(raw)
    if '左' not in s and '右' not in s:return raw
    return fixed(s.translate(str.maketrans('左右','右左')),n)
def mirror_ik(blob):
    data=bytearray(blob)
    for i in range(5,len(blob),21):
        data[i:i+20]=rename_side(blob[i:i+20],20)
    return bytes(data)

def reshape(v,opt):
    out=v.copy()
    first=bounded(opt.get('start',0),0,4294967295,'起始帧',True)
    last=bounded(opt.get('end') if opt.get('end') not in ('',None) else v.end,first,4294967295,'结束帧',True)
    speed=bounded(opt.get('speed',1),.01,100,'速度倍率')
    offset=bounded(opt.get('offset',0),-9999999,9999999,'时间偏移',True)
    gain=bounded(opt.get('gain',1),0,10,'表情强度')
    origin=0 if opt.get('zero',True) else first
    tracks=opt.get('tracks',KEYS)
    mirror=bool(opt.get('mirror',False));policy=opt.get('conflict','last')
    if not tracks:raise ValueError('至少保留一种轨道')
    if v.tail and v.tail.strip(b'\x00'):raise ValueError("检测到未知扩展记录，无法安全地重排该文件")
    dropped=0;conflicts=0
    def frame(t):
        f=origin+offset+int(np.floor((int(t)-first)/speed+.5))
        if not 0<=f<=4294967295:raise ValueError('帧号超出 VMD 范围，请调整偏移或截取范围')
        return f
    for i,(a,t) in enumerate(zip(v.arr+[v.iks],v.times())):
        if KEYS[i] not in tracks:
            if i<5:out.arr[i]=np.empty(0,TYPES[i])
            else:out.iks=[]
            continue
        valid=np.flatnonzero((t>=first)&(t<=last))
        dropped+=len(t)-len(valid)
        indices=valid[np.argsort(t[valid],kind='stable')]
        keep={}
        for j in indices:
            f=frame(t[j]);k=(f,a[j]['f0'] if i<2 else b'')
            if k in keep:
                conflicts+=1
                if policy=='error':raise ValueError(f'{LABELS[i]}在新第 {f} 帧发生冲突，已停止')
                if policy=='first':continue
            keep[k]=int(j)
        if i==5:
            out.iks=[(k[0],mirror_ik(a[j][1]) if mirror else a[j][1]) for k,j in keep.items()]
        else:
            b=a[list(keep.values())].copy() if keep else a[:0].copy()
            b['f1' if i<2 else 'f0']=[k[0] for k in keep]
            if mirror and len(b):
                if i<2:b['f0']=[rename_side(x) for x in b['f0']]
                if i in (0,2):
                    b['f2'][:,0]*=-1
                    b['f3'][:,1:3]*=-1
                if i==3:b['f2'][:,0]*=-1
            if i==1 and gain!=1:
                b['f2']*=gain
                if opt.get('clamp',True):np.clip(b['f2'],0,1,out=b['f2'])
            out.arr[i]=b
    if not sum(map(len,out.arr))+len(out.iks):raise ValueError('选定区间内没有保留的关键帧，请扩大范围或选择其他轨道')
    if (len(out.camera) or len(out.arr[3]) or len(out.arr[4])) and not (len(out.bones) or len(out.arr[1]) or out.iks):
        out.header=HEADER+CAMERA
    return out,{'conflicts':conflicts,'dropped':dropped}
def timeline(args,export=False):
    p=check_path(args['path'],'.vmd',256)
    v=load(p)
    if args.get('sheetOnly'):
        items=shots(v.camera,bounded(args.get('threshold',1),.1,8,'切镜阈值'))
        if not items:raise ValueError('本文件没有镜头轨道')
        folder=Output(args.get('out'),'分镜表_'+p.stem)
        with folder as d:(d/'分镜表.csv').write_bytes(shotfile(items))
        return folder.result(count=len(items))
    out,data=reshape(v,args);data['info']=out.info()
    if not export:return data
    folder=Output(args.get('out'),'时间轴_'+p.stem)
    with folder as d:
        (d/(safe_basename(p.stem)+'_调整.vmd')).write_bytes(out.checked())
        if len(out.camera):(d/'分镜表.csv').write_bytes(shotfile(shots(out.camera)))
        (d/'处理说明.txt').write_text(f"源文件 {p}\n已裁去 {data['dropped']} 条区间外记录。合并 {data['conflicts']} 条同轨同帧记录。\n仅处理原始关键帧。未在剪切点补关键帧。请在 MMD 检查区间首尾和 IK 状态。\n",encoding='utf-8-sig')
    return folder.result(**data)

