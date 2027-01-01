"""PMX 2.0/2.1 cursor. Keep byte offsets of strings for lossless edits."""
import struct as st
from array import array
import numpy as np
from functools import lru_cache
from common import check_path, fingerprint, digest, summary

class Model:
    def __init__(self,data):
        self.data=data
        i=0
        def skip(n):
            nonlocal i
            if n<0 or i+n>len(data):raise ValueError("PMX 数据截断或索引越界")
            i+=n
        def take(n):
            skip(n);return data[i-n:i]
        def uint(n=4):return int.from_bytes(take(n),'little')
        def idx(n):return int.from_bytes(take(n),'little',signed=True)
        def count(limit=2000000):
            n=uint()
            if n>limit:raise ValueError(f"PMX 声明的数量过大 · {n}")
            return n
        if take(4)!=b'PMX ':raise ValueError('需要有效的 PMX 文件')
        self.version=round(st.unpack('<f',take(4))[0],2)
        if self.version not in (2.0,2.1):raise ValueError('支持 PMX 2.0 和 2.1')
        head=take(uint(1))
        if len(head)<8:raise ValueError('PMX 头不完整')
        e,uv,v,t,m,b,o,h=self.ids=head[:8]
        if e>1 or uv>4 or not all(x in (1,2,4) for x in self.ids[2:]):raise ValueError('PMX 索引位数或编码异常')
        self.enc='utf8' if e else 'utf-16le'
        def string():return take(count(32*1024**2)).decode(self.enc)
        self.name,self.en=string(),string()
        string();string()
        n=self.nv=count(6_000_000)
        sizes=[b,2*b+4,4*b+16,2*b+40,4*b+16]
        self.first_vertex=i
        self.vertex_offsets=array('I')
        keep=n<=1100000
        for _ in range(n):
            if keep:self.vertex_offsets.append(i)
            i+=32+uv*16
            if i>=len(data) or data[i]>4:raise ValueError('无法读取 PMX 顶点权重')
            i+=1+sizes[data[i]]+4
        self.index_count=count(40_000_000)
        if self.index_count%3:raise ValueError('三角面索引数错误')
        self.face_at=i
        skip(self.index_count*v)
        self.textures=[];self.tex_slots=[]
        for _ in range(count(100000)):
            a=i;self.textures.append(string());self.tex_slots.append((a,i))
        self.shared_toon=[];self.shading=[];self.items=[];self.used=set();self.invalid=[]
        total=0
        for j in range(count(100000)):
            a=i;name=string();end=i;en=string()
            color=st.unpack('<4f',take(16))
            if not all(np.isfinite(color)):raise ValueError("材质颜色数值异常")
            light=st.unpack('<7f',take(28));flag=uint(1);edge=st.unpack('<5f',take(20))
            self.shading.append([x if np.isfinite(x) else 0. for x in light+edge])
            main=idx(t);sphere=idx(t);env=uint(1)
            shared=uint(1)
            if shared>1:raise ValueError("材质 Toon 标志错误")
            toon=-1 if shared else idx(t)
            self.shared_toon.append(uint(1) if shared else None)
            string()
            indices=count(40_000_000)
            if indices%3:raise ValueError('材质面数无效')
            for k in [main,sphere,toon]:
                if 0<=k<len(self.textures):self.used.add(k)
                elif k!=-1:self.invalid.append([j,k])
            self.items.append(Mat(a,end,name,en,self.textures[main] if 0<=main<len(self.textures) else '',main,sphere,toon,flag,indices,list(color),env))
            total+=indices
        if total!=self.index_count:raise ValueError("材质面数和网格不一致")
        self.bones=[];self.iks=[];self.grants=[];self.fixed_axes={}
        for j in range(count(200000)):
            name=string();en=string()
            x,y,z=st.unpack('<3f',take(12))
            parent=idx(b);layer=idx(4);flags=uint(2)
            if not all(map(np.isfinite,(x,y,z))):raise ValueError('骨骼坐标存在非数值')
            skip(b if flags&1 else 12)
            if flags&768:
                source=idx(b);ratio=st.unpack('<f',take(4))[0]
                self.grants.append([j,source,ratio,flags,layer])
            if flags&1024:self.fixed_axes[j]=st.unpack('<3f',take(12))
            if flags&2048:skip(24)
            if flags&8192:skip(4)
            if flags&32:
                target=idx(b);loops=uint();angle=st.unpack('<f',take(4))[0]
                links=[]
                for _ in range(count(4096)):
                    link=idx(b);limits=list(st.unpack('<6f',take(24))) if uint(1) else []
                    links.append([link,limits])
                self.iks.append([j,target,loops,angle,links])
            self.bones.append([name,parent,x,y,z,flags,en])
        self.morphs=[]
        for j in range(count(100000)):
            name=string();en=string();panel=uint(1);kind=uint(1);n=count(10_000_000)
            sizes=[o+4,v+12,b+28,v+16,v+16,v+16,v+16,v+16,m+113,o+4,h+25]
            if kind>=len(sizes):raise ValueError("未知 PMX 表情类型")
            self.morphs.append([name,kind,panel,n,i,en])
            skip(sizes[kind]*n)
        self.rigid=None;self.joint=None
        if i<len(data):
            for _ in range(count(300000)):
                string();string();skip(1)
                for _ in range(count()):skip(o if uint(1) else b)
            self.rigid=count(200000);self.physics_offset=i
            for _ in range(self.rigid):
                string();string();skip(b+61)
            self.joint=count(200000)
            for _ in range(self.joint):
                string();string();skip(1+2*h+96)
        self.sha=digest(data)

    def rewrite(self,names=None,textures=None):
        chunks=[];start=0
        def edit(slots,strings):
            nonlocal start
            if len(slots)!=len(strings):raise ValueError("替换数量不匹配")
            for (a,b),s in zip(slots,strings):
                if '\0' in s:raise ValueError("名称不能包含空字符")
                buf=s.encode(self.enc)
                chunks.extend((self.data[start:a],st.pack('<I',len(buf)),buf));start=b
        if textures is not None:edit(self.tex_slots,textures)
        if names is not None:edit([(m.start,m.end) for m in self.items],names)
        chunks.append(self.data[start:])
        buf=b''.join(chunks)
        return buf

    def checked(self,names=None,textures=None):
        buf=self.rewrite(names,textures)
        check=Model(buf)
        if (names is not None and [m.name for m in check.items]!=names) or (textures is not None and check.textures!=textures):
            raise ValueError('导出 PMX 名称校验失败')
        if check.rewrite([m.name for m in self.items] if names is not None else None,self.textures if textures is not None else None)!=self.data:
            raise ValueError('除指定字段外 PMX 数据发生变化，已中止')
        return buf

    def skeleton(self):
        pos={};parents={}
        for k,p,x,y,z,*_ in self.bones:
            if k not in pos:
                pos[k]=np.array([x,y,z],dtype=float)
                parents[k]=self.bones[p][0] if 0<=p<len(self.bones) else None
        if '頭' not in pos or pos['頭'][1]<=0:raise ValueError('需要标准日文骨骼「頭」，且头骨高度应为正数')
        for k in pos:
            a=k;visited=set()
            while a is not None:
                if a in visited or len(visited)>256:raise ValueError('骨骼父级存在循环或重名 · '+a)
                visited.add(a);a=parents.get(a)
        return pos,parents

    def colors(self):
        # Lightweight fallback for skeleton preview and projects opened off-stage.
        return [[*[round(255*max(0,min(1,v))) for v in m.color[:3]],m.count]
                for m in sorted(self.items,key=lambda r:-r.count)[:96] if m.color[3]>.1 and m.count>0]

    def info(self):
        head=next((b[3] for b in self.bones if b[0]=='頭'),None)
        return dict(name=self.name,en=self.en,version=self.version,vertices=self.nv,faces=self.index_count//3,
                    materials=len(self.items),textures=len(self.textures),bones=len(self.bones),morphs=len(self.morphs),
                    rigid=self.rigid,joints=self.joint,head=head,ik=len(self.iks),sha=self.sha)

    def edge_scale(self):
        # PMX appends each outline scale to the variable-length vertex record.
        offset=np.frombuffer(self.vertex_offsets,'<u4')
        if not len(offset):return b''
        starts=np.empty_like(offset)
        starts[:-1]=offset[1:]-4
        starts[-1]=self.face_at-8
        raw=np.frombuffer(self.data,'u1')
        factor=raw[starts[:,None]+np.arange(4,dtype=np.uint32)].view('<f4').ravel()
        return np.clip(np.nan_to_num(factor,nan=0.),0.,8.).tobytes()

    def mesh(self):
        n=self.nv
        if n>1100000 or self.index_count>7500000 or len(self.bones)>15000:
            raise ValueError("模型过大，已跳过三维预览，仍可导出")
        _,uv,v,_,_,b,_,_=self.ids
        # PMX records have variable lengths. Gather the interleaved attributes in
        # small contiguous chunks, preserving signed bone IDs and SDEF/QDEF weights.
        data=self.data
        src=np.frombuffer(data,'u1')
        offsets=np.frombuffer(self.vertex_offsets,'<u4')
        out=np.zeros((n,16),'<f4')
        def gather(start,size,dtype):
            return src[start[:,None]+np.arange(size,dtype=np.uint32)].view(dtype)
        for base in range(0,n,24576):
            starts=offsets[base:base+24576]
            block=out[base:base+len(starts)]
            block[:,:8]=gather(starts,32,'<f4')
            addr=starts+(32+uv*16)
            types=src[addr]
            for kind,k in enumerate((1,2,4,2,4)):
                rows=np.flatnonzero(types==kind)
                if not len(rows):continue
                at=addr[rows]+1
                block[rows,8:8+k]=gather(at,k*b,'<i%d'%b)
                if k==1:block[rows,12]=1
                elif k==2:
                    r=gather(at+2*b,4,'<f4')[:,0]
                    block[rows,12]=r
                    block[rows,13]=1.-r.astype(float)
                else:block[rows,12:]=gather(at+4*b,16,'<f4')
        indices=np.frombuffer(data,dtype='<u%d'%v,count=self.index_count,offset=self.face_at).astype('<u4').reshape(-1,3)
        if not n or not len(indices) or indices.max()>=n or not np.isfinite(out).all():raise ValueError('网格为空或含无效顶点')
        out[:,[2,5]]*=-1
        out[:,8:12]=np.clip(out[:,8:12],0,max(0,len(self.bones)-1))
        return out.tobytes()+indices[:,[0,2,1]].tobytes()

from collections import namedtuple
Mat=namedtuple('Mat','start end name en tex tid sphere toon flags count color env',defaults=[0])
@lru_cache(maxsize=3)
def _open(path,stamp):return Model(path.read_bytes())
def load(path,refresh=False):
    path=check_path(path,'.pmx')
    if refresh:return Model(path.read_bytes())
    return _open(path,fingerprint(path))

