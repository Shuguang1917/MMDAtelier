"""Material editing, local texture inspection, relinking and copy-only bundles."""
import re, io, csv, shutil, hashlib, os, unicodedata
from pathlib import Path, PureWindowsPath
from functools import lru_cache
from PIL import Image, ImageOps
import pmxio
from common import CACHE,DEMO,check_path,below,fingerprint,safe_basename,Output,table,digest,stamp,bounded
from translate import groups,infer,names_for
ALLOWED={'.jpg','.jpeg','.png','.tga','.bmp','.tif','.tiff','.dds','.webp','.sph','.spa','.gif','.jfif','.ppm'}
def collapse(s):return unicodedata.normalize('NFKC',s.strip()).casefold()
def rel_path(p,ref):
    ref=ref.strip().replace('\\','/')
    if not ref or '\0' in ref or ':' in ref or ref.startswith('/') or any(x in ref for x in ['*','?']):return None
    if PureWindowsPath(ref).suffix.lower() not in ALLOWED:return None
    try:
        f=(p.parent/ref).resolve()
        if not below(f,p.parent):return None
        return f
    except (ValueError,OSError,RuntimeError):return None

def validate_name(s,maxlen=256):
    if not isinstance(s,str) or not s.strip() or len(s)>maxlen or re.search(r'[\x00-\x1f]',s):raise ValueError(f'名称须为 1–{maxlen} 个字符，不能含有换行')
    return s.strip()

def names(rows,args):
    tag=bool(args.get("tag",True));prefix=args.get("prefix","")
    if prefix:prefix=validate_name(prefix,32)
    fixed=[]
    for r in rows:
        g=validate_name(r['group'],40);c=validate_name(r['cn'])
        if '】' in g or '【' in g:raise ValueError("分组名不可包含分组括号")
        fixed.append((g,c,r.get("why","手动")))
    raw=names_for(fixed,tag)
    return [prefix+s for s in raw]

def materials(args):
    p=check_path(args['path'],'.pmx')
    model=pmxio.load(p);rows=[]
    rulemap={collapse(k):v for k,v in args.get('rules',{}).items()}
    for i,m in enumerate(model.items):
        g,c,w=infer(m)
        override=rulemap.get(collapse(m.name))
        if override:g,c,w=override['group'],override['cn'],'个人词典'
        tex=rel_path(p,m.tex)
        rows.append(dict(i=i,group=g,cn=c,why=w,orig=m.name,en=m.en,tex=m.tex,tid=m.tid,faces=m.count//3,
                    color=[round(max(0,min(1,f))*255) for f in m.color],missing=bool(m.tex and not (tex and tex.is_file()))))
    return dict(path=str(p),name=model.name,sha=model.sha,groups=groups,rows=rows)

def mat_csv(model,rows,newnames):
    return table(['材质索引','分组','导出名称','原名称','英文名','贴图','依据','编辑名称'],
        [[i,r['group'],newnames[i],model.items[i].name,model.items[i].en,model.items[i].tex,r.get('why','手动'),r['cn']] for i,r in enumerate(rows)])

def import_rules(path):
    p=check_path(path,'.csv',8)
    rules={}
    with p.open(encoding='utf-8-sig',newline='') as f:
        for r in csv.DictReader(f):
            if not all(k in r for k in ('原名称','分组')):raise ValueError('CSV 至少需要「原名称」「分组」「编辑名称」三列')
            if not r['原名称']:continue
            new=r.get('编辑名称') or re.sub('^【[^】]+】','',r.get('导出名称') or '')
            if len(rules)>=5000:raise ValueError('词典最多导入 5000 条')
            rules[r['原名称']]=dict(group=validate_name(r['分组'],40),cn=validate_name(new))
    if not rules:raise ValueError('没有可用的词典条目')
    return rules

def export_material(args):
    p=check_path(args['path'],'.pmx')
    model=pmxio.load(p,refresh=True)
    rows=args['rows']
    if args['sha']!=model.sha or len(rows)!=len(model.items) or any(i!=r['i'] for i,r in enumerate(rows)):
        raise ValueError('模型已改变或材质顺序不符，请重新打开 PMX')
    if not rows:raise ValueError('这个模型没有材质')
    newnames=names(rows,args)
    if args.get('csvOnly'):
        o=Output(args.get('out'),'材质表_'+p.stem)
        with o as d:(d/'材质表.csv').write_bytes(mat_csv(model,rows,newnames))
        return o.result()
    if args.get('bundle') or below(p,DEMO):
        return bundle(dict(path=str(p),sha=model.sha,out=args.get('out'),material=True),newnames,mat_csv(model,rows,newnames))
    buf=model.checked(names=newnames)
    report=mat_csv(model,rows,newnames)
    for j in range(10000):
        base=safe_basename(p.stem)+'_材质中文'+(f'_{j+1}' if j else '')
        pmx=p.with_name(base+'.pmx');csvpath=p.with_name(base+'.csv')
        if pmx.exists() or csvpath.exists():continue
        created=[]
        try:
            for path,data in ((pmx,buf),(csvpath,report)):
                with path.open('xb') as f:
                    created.append(path);f.write(data)
            return dict(folder=str(p.parent),files=[pmx.name,csvpath.name])
        except Exception:
            for path in created:
                try:path.unlink()
                except OSError:pass
            raise
    raise ValueError("重名文件过多，无法命名")

def image_open(path):
    im=Image.open(path)
    if im.width*im.height>64_000_000:
        im.close();raise ValueError('贴图过大，跳过预览或缩放')
    return im

def info_one(f,hashed):
    if f is None:return dict(status='outside',size=0)
    if not f.is_file():return dict(status='missing',size=0)
    size=f.stat().st_size
    result=dict(size=size,status='ok')
    if size>256*1024**2:return dict(status='large',size=size)
    try:
        with image_open(f) as im:result.update(width=im.width,height=im.height,format=im.format)
    except (OSError,ValueError,Image.DecompressionBombError):result['status']='unknown'
    if hashed:
        h=hashlib.sha256()
        with f.open('rb') as file:
            for chunk in iter(lambda:file.read(1048576),b''):h.update(chunk)
        result['hash']=h.hexdigest()
    return result

def repair_index(search):
    index={}
    if not search:return index
    root=Path(search).resolve()
    if not root.is_dir() or root==root.parent:raise ValueError('请指定一个贴图文件夹，不要选择整个磁盘')
    for j,p in enumerate(root.rglob('*')):
        if j>80000:raise ValueError('检索目录过大，请选择更小的贴图文件夹')
        if p.suffix.lower() in ALLOWED and p.is_file() and below(p,root):
            index.setdefault(collapse(p.name),[]).append(p)
    return index

def texture_scan(args,internal=False):
    p=check_path(args['path'],'.pmx')
    model=pmxio.load(p,refresh=internal)
    if internal and model.sha!=args['sha']:raise ValueError("原 PMX 已变化，请重新扫描")
    lookup=repair_index(args.get("search",""));rows=[];seen={};files=[]
    for i,ref in enumerate(model.textures):
        f=rel_path(p,ref);candidates=[]
        if not (f and f.is_file()):
            candidates=lookup.get(collapse(PureWindowsPath(ref).name),[])
            if len(candidates)==1:f=candidates[0]
        a=info_one(f,args.get('hash',True) or internal)
        if len(candidates)==1:a['repair']=str(f)
        if len(candidates)>1:a['multiple']=len(candidates)
        h=a.get('hash')
        if h and h in seen:a['duplicate']=seen[h]
        elif h:seen[h]=i
        rows.append(dict(i=i,path=ref,used=i in model.used,**a));files.append(f)
    if internal:return p,model,rows,files
    return dict(path=str(p),name=model.name,sha=model.sha,rows=rows,invalid=model.invalid)

def thumb_name(f,edge):
    if not f or not f.is_file() or f.stat().st_size>128*1024**2:return ''
    return hashlib.sha256((str(f)+fingerprint(f)+str(edge)).encode('utf8')).hexdigest()[:32]+'.png'

def thumb(f,edge=256):
    name=thumb_name(f,edge)
    if not name:return ''
    dest=CACHE/name
    if not dest.exists():
        try:
            with image_open(f) as im:
                # Decode once per resolution in a private, per-window directory.
                # Only thumbnails use the cheaper filter. The export path is unchanged.
                filt=Image.Resampling.BILINEAR if edge<=512 else Image.Resampling.LANCZOS
                im.thumbnail((edge,edge),filt,reducing_gap=1.1 if edge<=512 else 2.)
                im.convert('RGBA').save(dest,compress_level=1)
        except (OSError,ValueError,Image.DecompressionBombError):
            dest.unlink(missing_ok=True)
            return ''
    return name

def sample_color(args):
    # No metadata or original pixels are written to disk. Only a small sample
    # is sent to the local palette worker. UNC sources are deliberately excluded.
    raw=str(args.get('path','')).strip()
    if raw.startswith(('\\\\','//')):raise ValueError('请使用本机图片')
    f=check_path(raw,None,64)
    if str(f).startswith('\\\\'):raise ValueError('请使用本机图片')
    if f.suffix.lower() not in ALLOWED and f.name.lower()!='transcodedwallpaper':
        raise ValueError('请选择 PNG、JPEG、WebP、BMP、TGA 或 TIFF 图片')
    try:
        with image_open(f) as im:
            if im.width*im.height>32000000:raise ValueError('取色图片超过 3200 万像素，请缩小后重试')
            im.thumbnail((80,80),Image.Resampling.BILINEAR,reducing_gap=1.2)
            rgba=im.convert('RGBA')
            pixels=[(r<<16)|(g<<8)|b for r,g,b,a in rgba.get_flattened_data() if a>=112]
    except (OSError,Image.DecompressionBombError):
        raise ValueError('取色失败，请使用能正常打开的本机图片')
    if not pixels:raise ValueError('图片完全透明，请换一张图片')
    return pixels

def thumbs(args):
    path=check_path(args['path'],'.pmx')
    model=pmxio.load(path)
    ids=sorted({int(i) for i in args.get('ids',[]) if 0<=int(i)<len(model.textures)})[:96]
    result={}
    for i in ids:
        f=rel_path(path,model.textures[i])
        # Reuse the viewport thumbnail where possible, avoiding a second 4K decode.
        name=''
        for size in (256,384,512,768,1024):
            key=thumb_name(f,size)
            if not key:break
            if (CACHE/key).is_file():name=key;break
        result[str(i)]=name or thumb(f)
    return result

def asset_report(rows,refs):
    return table(['索引','源引用','输出引用','引用中','状态','匹配路径','尺寸','字节数','原 SHA256'],[
        [i,r['path'],refs[i],r['used'],r['status'],r.get('repair',''),str(r.get('width',''))+'×'+str(r.get('height','')),r['size'],r.get('hash','')] for i,r in enumerate(rows)])

def bundle(args,newnames=None,material_table=None):
    p,model,rows,files=texture_scan(args,True)
    cap=bounded(args.get('edge',0),0,16384,'最长边',True)
    if cap and cap<64:raise ValueError('贴图最长边最少 64 像素')
    if args.get('reportOnly'):
        o=Output(args.get('out'),'贴图检查_'+p.stem)
        with o as d:(d/'贴图清单.csv').write_bytes(asset_report(rows,model.textures))
        return o.result()
    if model.invalid:raise ValueError('模型内有越界材质引用，无法无损整理。请先修复 PMX。')
    missing=[r for r in rows if r['used'] and r['status'] in ('outside','missing','large')]
    if missing:raise ValueError(f'有 {len(missing)} 个引用中的贴图无法复制。请指定查找目录，或只导出检查表。首项为 '+missing[0]['path'])
    o=Output(args.get('out'),('材质中文_' if newnames else '模型整理_')+p.stem)
    refs=[];seen={};converted=0;nfile=0;size=0
    with o as root:
        d=root/'textures';d.mkdir()
        for i,(r,f) in enumerate(zip(rows,files)):
            if (args.get('skipUnused',True) and not r['used']) or r['status'] in ('missing','outside','large'):
                # Preserve table size without carrying unsafe absolute paths to exported models.
                refs.append('textures\\unused_%04d.png'%i);continue
            k=(r.get('hash'),f.suffix.lower())
            if k[0] and k in seen and args.get('dedup',True):refs.append(seen[k]);continue
            convert=cap and max(r.get('width',0),r.get('height',0))>cap and f.suffix.lower() in ('.png','.jpg','.jpeg','.bmp','.tga','.tif','.tiff','.webp')
            ext='.png' if convert else f.suffix.lower()
            target=d/(('%04d_'%i)+safe_basename(f.stem,'map')[:32]+ext)
            if convert:
                with image_open(f) as im:
                    im=im.convert('RGBA')
                    im.thumbnail((cap,cap),Image.Resampling.LANCZOS)
                    im.save(target)
                converted+=1
            else:shutil.copyfile(f,target)
            nfile+=1;size+=target.stat().st_size
            ref=str(target.relative_to(root)).replace('/','\\')
            refs.append(ref);seen[k]=ref
        label=safe_basename(p.stem)+('_材质中文' if newnames else '_整理')+'.pmx'
        (root/label).write_bytes(model.checked(newnames,refs))
        if any(not (root/refs[i]).is_file() for i in model.used):raise ValueError('复制后贴图检查不通过')
        (root/'贴图清单.csv').write_bytes(asset_report(rows,refs))
        if material_table:(root/'材质表.csv').write_bytes(material_table)
    return o.result(count=nfile,converted=converted,size=size)

