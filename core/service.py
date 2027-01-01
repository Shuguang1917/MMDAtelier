"""JSON-lines worker, one per window. Standard I/O is private to its local parent."""
import sys, os, json, traceback, time, warnings
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import numpy as np
from common import CACHE, DATA, DEFAULT_OUT, DEMO, BASE, template_example, check_path, summary, read_json, below
import assets, pmxio, vmdio, audio, inspectors, sources, fit, preview, composition, sequences

def lib_defaults():
    docs=Path.home()/'Documents'
    return [f for f in [docs/'MMDfit'/'参考模型',Path(os.environ.get('MMD_ATELIER_MODEL_DIR') or docs/'MMDAtelier'/'Models')] if f.is_dir()]

def find(args):
    p=check_path(args['motion'],'.vmd')
    folders=[sources.CACHE]
    if args.get('library'):
        folder=Path(args['library']).resolve()
        if not folder.is_dir() or folder==folder.parent:raise ValueError('请选择具体的参考模型文件夹')
        folders.append(folder)
    if args.get('defaults',True):folders.extend(lib_defaults())
    if below(p,DEMO):folders.append(DEMO)
    s,hits=sources.match(p,folders)
    return dict(query=s,total=len(hits),folders=list(map(str,folders)),
                candidates=[dict(rank=r,name=n,path=str(p)) for r,n,p in hits[:100]],
                exact=str(hits[0][2]) if hits and hits[0][0]>=95 and (len(hits)==1 or hits[1][0]<hits[0][0]) else None)
def import_source(args):
    files=sources.download(args['url']) if args.get('url') else sources.unpack(check_path(args.get('path'),'.zip .pmx'))
    return [dict(path=str(p),name=sources.names(p)[0]) for p in files]

def inspect_file(value):
    p=check_path(value,'.vmd .pmx .wav',1536)
    ext=p.suffix.lower()
    if ext=='.vmd':info=vmdio.load(p).info()
    elif ext=='.pmx':
        model=pmxio.load(p);info=dict(model.info(),colors=model.colors())
    else:info=audio.wav_meta(p)
    return dict(**summary(p),ext=ext,info=info)
def files(args):
    results=[]
    for value in args.get('paths',[])[:128]:
        try:results.append(inspect_file(value))
        except Exception as exc:results.append(dict(path=str(value),error=str(exc)))
    return results
def boot(args):
    return dict(out=str(DEFAULT_OUT),demo=template_example(),version='1.2.0',
        library=str(sources.CACHE),roots=list(map(str,lib_defaults())),base=str(BASE),data=str(DATA),cache=str(CACHE))
def mat_names(args):
    return assets.names(args['rows'],args)
def rules(args):return assets.import_rules(args['path'])

ops={'boot':boot, 'files':files,'find':find,'importSource':import_source,
     'preview':preview.render,'textureChunk':preview.texture_chunk,'sampleColor':assets.sample_color,'flush':preview.flush,'mesh':preview.load_mesh,'exportFit':fit.export,
     'audit':composition.audit,'exportAudit':lambda a:composition.audit(a,True),
     'inspectVmd':lambda a:vmdio.inspect(a['path'],a.get('threshold',1)),
     'reshape':sequences.timeline,'exportTime':lambda a:sequences.timeline(a,True),
     'overlay':sequences.overlay,'exportOverlay':lambda a:sequences.overlay(a,True),
     'materials':assets.materials,'names':mat_names,'rules':rules,
     'thumbs':assets.thumbs,'exportMaterial':assets.export_material,
     'textures':assets.texture_scan,'exportTextures':assets.bundle,
     'map':inspectors.mapping,'exportMap':inspectors.remap,'blink':inspectors.blink,
     'check':inspectors.check,'exportCheck':lambda a:inspectors.check(a,True),
     'audio':audio.analyse,'grid':audio.grid,'exportGrid':lambda a:audio.grid(a,True),'lips':audio.lips}

def main():
    for raw in sys.stdin.buffer:
        try:
            req=json.loads(raw)
            if req.get('op')=='quit':return
            name=req['op']
            if name not in ops:raise ValueError('未知的工具请求')
            result=ops[name](req.get('args',{}))
            line=json.dumps({'ok':True,'result':result},ensure_ascii=False,allow_nan=False,separators=(',',':'),
                            default=lambda n:n.item() if isinstance(n,np.generic) else str(n))
        except Exception as exc:
            if isinstance(exc,UnicodeEncodeError):err='名称含 VMD 不支持的字符，请改用 CP932 可表示的名称'
            elif isinstance(exc,UnicodeDecodeError):err='文件文字编码无效，请检查文件格式'
            elif isinstance(exc,PermissionError):err='没有读取或写入权限，请检查文件占用和目录权限。'+str(exc)
            elif isinstance(exc,MemoryError):err='可用内存不足，请选择更小的文件或减少预览负载'
            else:err=str(exc) or '无法处理该文件'
            if not isinstance(exc,(ValueError,OSError)):
                traceback.print_exc(file=sys.stderr)
            line=json.dumps({'ok':False,'error':err},ensure_ascii=False)
        sys.stdout.buffer.write(line.encode('utf8',errors='replace')+b'\n');sys.stdout.buffer.flush()
if __name__=='__main__':main()

