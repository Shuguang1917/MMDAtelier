"""Project diagnostics, PMX-to-VMD name mapping and expression tools."""
from pathlib import Path
from collections import Counter,defaultdict
import random, re, unicodedata
import numpy as np
from common import Output, table, bounded, safe_basename, check_path
import audio, pmxio, vmdio, assets

def canon(s):
    return re.sub(r'[\s_\-・.]+','',unicodedata.normalize('NFKC',s).lower())

def mapping(args):
    model=pmxio.load(args['target']) if args.get('target') else None
    src=vmdio.load(args['motion']) if args.get('motion') else None
    result={}
    for i,key in enumerate(('bone','morph')):
        rows=[];defs=[];alias=defaultdict(set)
        if model:
            for row in (model.bones if i==0 else model.morphs):
                n=row[0]
                try:vmdio.fixed(n);allowed=True
                except (UnicodeError,ValueError):allowed=False
                defs.append(dict(name=n,en=row[-1],ok=allowed,group=row[2] if i else None))
                if allowed:
                    for nm in (n,row[-1]):
                        if nm and canon(nm):alias[canon(nm)].add(n)
        choices=set(r['name'] for r in defs if r['ok'])
        if src:
            counts=Counter(src.arr[i]['f0'])
            for raw,n in counts.most_common():
                k=vmdio.text(raw);cand=alias.get(canon(k),set())
                exact=k in choices
                label=k if exact else sorted(cand)[0] if len(cand)==1 else ''
                rows.append(dict(name=k,count=n,exact=exact,suggest=label,code=bytes(raw).hex()))
        result[key]=dict(defs=defs,rows=rows)
    return result

def remap(args):
    p=check_path(args['motion'],'.vmd')
    v=vmdio.load(p).copy()
    changes=args.get('changes',{})
    only=args.get('only',False)
    report=[]
    if only:
        v.arr[0]=v.arr[0][:0];v.arr[2:]=[r[:0] for r in v.arr[2:]];v.iks=[]
    for i,k in enumerate(('bone','morph')):
        a=v.arr[i]
        old=a['f0'].copy()
        remove=np.zeros(len(a),bool)
        for code,entry in changes.get(k,{}).items():
            raw=bytes.fromhex(code)
            mask=old==raw
            if not mask.any():continue
            if entry.get('skip'):
                remove|=mask;to='移除';gain=0
            else:
                to=entry.get('name','').strip()
                if to:
                    try:a['f0'][mask]=vmdio.fixed(to)
                    except UnicodeError:raise ValueError('该名称不兼容 VMD 的 CP932 编码 · '+to)
                else:to=vmdio.text(raw)
                gain=bounded(entry.get('gain',1),0,5,'表情强度') if i else 1
                if gain!=1:a['f2'][mask]=np.clip(a['f2'][mask]*gain,0,1)
            report.append([vmdio.LABELS[i],vmdio.text(raw),to,int(mask.sum()),gain])
        # Do not silently combine two different animation channels.
        reverse={}
        for before,after in set(zip(old[~remove],a['f0'][~remove])):
            if after in reverse and reverse[after]!=before:raise ValueError('有多条轨道映射到同一名称，请先排除重复项 · '+vmdio.text(after))
            reverse[after]=before
        v.arr[i]=a[~remove]
    if not (len(v.arr[0]) or len(v.arr[1])):raise ValueError("当前选项没有可导出的骨骼或表情")
    if only and v.tail.strip(b'\0'):raise ValueError("文件有附加记录，不适合单独提取表情")
    if args.get('stamp') and args.get('target'):
        name=pmxio.load(args['target']).name.encode('cp932','replace')[:20].decode('cp932','ignore')
        if name:v.header=vmdio.HEADER+vmdio.fixed(name,20)
    o=Output(args.get('out'),'轨道映射_'+p.stem)
    with o as d:
        (d/('表情.vmd' if only else '重新映射.vmd')).write_bytes(v.checked())
        (d/'轨道映射.csv').write_bytes(table(['类型','原名','目标','记录数','倍率'],report))
    return o.result(count=len(report))

def blink(args):
    k=vmdio.fixed(args.get('name','まばたき'))
    start=bounded(args.get('start',0),0,500000,'起点',True)
    end=bounded(args.get('end',1800),start+4,500000,'终点',True)
    lo=bounded(args.get('lo',65),8,1000,'最短间隔',True)
    hi=bounded(args.get('hi',150),lo,5000,'最长间隔',True)
    close=bounded(args.get('close',2),1,15,'闭眼时长',True)
    hold=bounded(args.get('hold',1),0,15,'保持时长',True)
    open_=bounded(args.get('open',3),1,20,'睁眼时长',True)
    power=bounded(args.get('power',1),0,1,'闭眼强度')
    rng=random.Random(bounded(args.get('seed',42),0,2**31-1,'随机种子',True))
    records=[];f=start
    while f+lo+close+hold+open_<=end:
        f+=rng.randint(lo,min(hi,end-close-hold-open_-f))
        records.extend([(f,0),(f+close,power)])
        if hold:records.append((f+close+hold,power))
        f+=close+hold+open_;records.append((f,0))
    if not records:raise ValueError('区间过短，请放宽区间或缩短间隔')
    v=vmdio.Vmd(name='MMD Atelier')
    a=np.zeros(len(records),vmdio.MORPH)
    a['f0']=k;a['f1'],a['f2']=zip(*records)
    v.arr[1]=a
    o=Output(args.get('out'),'自然眨眼')
    with o as d:(d/'眨眼.vmd').write_bytes(v.checked())
    return o.result(count=len(a))

def check(args,export=False):
    items=[];data={};cols=[]
    def add(level,title,detail,go='fit'):
        items.append(dict(level=level,title=title,detail=detail,go=go))
    target=None;motion=None;ends={}
    for key,role in [('target','目标模型'),('source','参考模型'),('motion','动作'),('camera','镜头'),('audio','音乐')]:
        if not args.get(key):continue
        try:
            p=Path(args[key])
            if key in ('source','target'):
                model=pmxio.load(p,refresh=True)
                if key=='target':target=model
                info=data[key]=model.info()
                cols.append([role,model.name or p.stem,str(model.nv)+' 顶点',str(len(model.bones))+' 骨骼'])
                try:model.skeleton()
                except ValueError as e:add('err',role+' · 适配受限',str(e))
                else:add('ok',role+' · 头骨高度 %.3f'%info['head'],f"PMX {model.version} · {info['materials']} 个材质，{info['morphs']} 个表情，{info['ik']} 个 IK")
                if key!='target':continue
                missing=[]
                for i in sorted(model.used):
                    f=assets.rel_path(p,model.textures[i])
                    if not f or not f.is_file():missing.append(model.textures[i])
                if missing or model.invalid:add('err','贴图引用需检查',f'{len(missing)} 张缺失或超出模型目录，{len(model.invalid)} 个索引越界。'+'、'.join(missing[:16]),'textures')
                else:add('ok',f'{len(model.used)} 个贴图引用路径有效',f'{len(model.textures)-len(model.used)} 项不在材质引用中。可在贴图页核对重复内容。','textures')
                for nm,off,lab in [(model.bones,0,'骨骼'),(model.morphs,0,'表情'),(model.items,2,'材质')]:
                    dup=[s for s,n in Counter(r[off] for r in nm).items() if n>1]
                    if dup:add('warn',f'{len(dup)} 个{lab}重名','、'.join(dup[:30]),'materials' if off else 'mapping')
            elif key=='audio':
                info=data[key]=audio.wav_meta(p);ends[role]=info['seconds']
                cols.append([role,p.name,'%.2f 秒'%ends[role],str(info['rate'])+' Hz'])
                add('ok','PCM WAV 可读',f"{info['channels']} 声道 · {info['bits']} 位 · 约 {info['frames']} 帧",'beat')
            else:
                v=vmdio.load(p);info=data[key]=v.info();ends[role]=v.end/30
                if key=='motion':motion=v
                cols.append([role,p.name,'%.2f 秒'%ends[role],str(v.end)+' 帧'])
                if key=='camera' and not len(v.camera):add('err','镜头轨道为空','请检查是否选错了 VMD。','timeline')
                elif key=='motion' and not len(v.bones):add('warn','缺少骨骼轨道','可用于表情分析，不能用于动作适配。','mapping')
                else:add('ok',role+' · ' + ' / '.join(t['label'] for t in info['tracks']),f"总计 {info['total']} 条记录，末帧 {info['end']}。",'timeline')
                dup=sum(t['dupes'] for t in info['tracks'])
                if dup:add('warn',f'{role}有 {dup} 条同轨同帧冲突','可用时间轴工具指定保留较早或较晚记录。','timeline')
                if info['tail']:add('warn',role+'有尾部扩展数据',f"{info['tail']} 字节，部分时间轴操作会被限制。",'timeline')
                if len(v.camera):
                    f=vmdio.angles(v.camera)
                    n=int(np.count_nonzero((f==0)|(f>=180)))
                    if n:add('err','镜头视角超出范围',f'有 {n} 个视角不在 1–179 度之间。','timeline')
                    if np.any(vmdio.view(v.camera)[:,60]):add('warn','镜头使用正交投影','工坊仅近似正交取景，建议回到 MMD 核对。')
                    n=len(vmdio.shots(v.camera))
                    add('ok',f'估计有 {n} 段镜头','依据相邻帧的距离、位置、旋转、视角突变估计，支持调节阈值。','timeline')
        except Exception as exc:add('err',role+'读取失败',str(exc))
    if motion and target:
        mp=mapping(args)
        for k,lab in [('bone','骨骼'),('morph','表情')]:
            rows=mp[k]['rows']
            if not rows:continue
            miss=[r['name'] for r in rows if not r['exact']]
            add('warn' if miss else 'ok',f"{lab}同名匹配 {len(rows)-len(miss)} / {len(rows)}",
                ('未精确匹配 · '+'、'.join(miss[:48])+(' …' if len(miss)>48 else '')) if miss else "目标模型包含所有同名轨道，仍需检查动作效果。",'mapping')
    if len(ends)>=2:
        gap=max(ends.values())-min(ends.values())
        add('warn' if gap>1 else 'ok','素材末帧相差 %.2f 秒'%gap,'  /  '.join(f'{r} {t:.2f} 秒' for r,t in ends.items())+'。长度差可能来自留白，不能单独判定音画同步。','timeline')
    if not items:raise ValueError('请先加入模型、动作、镜头或 WAV')
    items.sort(key=lambda a:['err','warn','ok'].index(a['level']))
    if not export:return dict(items=items,cols=cols,data=data)
    o=Output(args.get('out'),'工程体检')
    with o as d:
        (d/'工程体检.csv').write_bytes(table(['状态','项目','详情'],[[{'err':'异常','warn':'复查','ok':'通过'}[r['level']],r['title'],r['detail']] for r in items]))
        (d/'素材.csv').write_bytes(table(['素材','名称','规模','参数'],cols))
    return o.result()

