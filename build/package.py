"""Build portable program and a rebuildable, offline source ZIP from an explicit file set."""
from __future__ import annotations
from pathlib import Path
from datetime import datetime
import hashlib, shutil, zipfile, os, re, argparse, json
from html.parser import HTMLParser

ROOT=Path(__file__).resolve().parents[1]
TAG="MMDAtelier-1.2.1"
BIN=TAG+"-Win64"
SRC=TAG+"-Source"
SDK=['Microsoft.Web.WebView2.Core.dll','Microsoft.Web.WebView2.WinForms.dll','WebView2Loader.dll']
SAMPLE=['Focus.vmd','Step.vmd','Lumi.pmx','Lumi_Ref.pmx','Lumi_shell.png','Lumi_coat.png']
DOCS=['使用说明.html','先读我.txt','实测报告.txt']
ICE=['镜头适配','构图巡检','分屏对比','智能精简','参考角色','材质分组','贴图整理','时间轴','工程体检','轨道映射','节拍标记','动态主题','预览性能','骨架模式','Lumi','Lumi特写']
RUNTIME=ROOT/'build'/'runtime314'
def hash_file(f):
    h=hashlib.sha256()
    with f.open('rb') as fp:
        for b in iter(lambda:fp.read(2**20),b''):h.update(b)
    return h.hexdigest()
def put(src,dst):
    src=ROOT/src
    if not src.is_file() or not src.resolve().is_relative_to(ROOT) or src.is_symlink():
        raise FileNotFoundError(src)
    dst.parent.mkdir(exist_ok=True,parents=True)
    if dst.exists():raise FileExistsError(dst)
    if src.name in ['先读我.txt','实测报告.txt','第三方说明.txt','构建说明.txt']:
        s=src.read_text(encoding='utf-8-sig')
        dst.write_text(s,encoding='utf-8-sig',newline='\r\n')
    else:shutil.copy2(src,dst)
def copytree(root,folder,patterns):
    for pattern in patterns:
        for f in (ROOT/folder).glob(pattern):
            if f.is_file() and '__pycache__' not in f.parts:
                put(f,root/f.relative_to(ROOT))
def common(root,source=False):
    for name in ('LICENSE','LICENSE-NOTICE.md'):
        put(name,root/name)
    copytree(root,'core',['*.py'])
    put('core/physics275.exe',root/'core'/'physics275.exe')
    if source:
        for name in ['physics275.cpp','physics275.ps1']:put('build/'+name,root/'build'/name)
    copytree(root,'ui',['*.html','*.js','*.css','*.svg','vendor/*.woff2','vendor/*.js','vendor/monet/**/*.js'])
    copytree(root,'licences',['*.txt'])
    for name in SAMPLE:put('sample/'+name,root/'sample'/name)
    docroot=root/'docs' if source else root
    for name in DOCS:put('docs/'+name,docroot/name)
    for id in ICE:put('docs/images/'+id+'.png',docroot/'images'/(id+'.png'))
    runtime=root/'build'/'runtime314' if source else root/'runtime'
    for f in sorted(RUNTIME.rglob('*')):
        if not f.is_file() or '__pycache__' in f.parts or f.suffix in ('.pyc','.log','.bak'):continue
        put(f,runtime/f.relative_to(RUNTIME))
    for entry in ['python.exe','python314.dll','python314._pth','python314.zip','Lib/PIL/Image.py','Lib/numpy/__init__.py']:
        if not (runtime/entry).is_file():raise FileNotFoundError(entry)
    if source:
        put('ui/mark.svg',docroot/'ui/mark.svg')
        copytree(root,'app',['*.cs','*.ico','*.manifest'])
        for name in [*SDK,'compile.ps1','package.py','runtime.py','demo.py','lumi_blend.py','extract_monet.py']:
            put('build/'+name,root/'build'/name)
        for name in ['regress.py','desktop.ps1','desktop.js','monet.js','no-gl.js','physics.js','antialias.js']:
            put('tests/'+name,root/'tests'/name)
        put('构建说明.txt' if (ROOT/'构建说明.txt').is_file() else 'docs/构建说明.txt',root/'构建说明.txt')
        if (ROOT/'README.md').is_file():put('README.md',root/'README.md')
        if (ROOT/'README.en.md').is_file():
            put('README.en.md',root/'README.en.md')
            for image in ('hero.png','camera.png','palette.png'):
                put('docs/promo/'+image,root/'docs/promo'/image)
    else:
        for name in [*SDK,'MMDAtelier.exe']:put(name,root/name)
    if len(list((root/'ui/vendor/monet').rglob('*.js')))!=30:
        raise ValueError("Incomplete Material Color Utilities")
    validate_docs(docroot)
def validate_docs(root):
    class Links(HTMLParser):
        def __init__(self):
            super().__init__()
            self.ids=set();self.refs=[]
        def handle_starttag(self,tag,attrs):
            d=dict(attrs)
            if 'id' in d:self.ids.add(d['id'])
            for a in ('src','href'):
                if a in d:self.refs.append(d[a])
    document=Links()
    document.feed((root/'使用说明.html').read_text(encoding='utf-8'))
    for path in document.refs:
        if path.startswith('https://'):continue
        if path.startswith('#'):
            if path[1:] not in document.ids:raise ValueError('Broken anchor '+path)
        elif not (root/path).is_file():raise FileNotFoundError(path)
def inventory(root):
    return {p.relative_to(root).as_posix():hash_file(p) for p in sorted(root.rglob('*')) if p.is_file()}
def verify(root,archive):
    inv=inventory(root)
    forbidden={'fixtures.json','qa.jsonl','AtelierQA.exe','worker.log','WebView','WebView2Launcher.exe','__pycache__','mmda'}
    for f in root.rglob('*'):
        if any(b in forbidden for b in f.relative_to(root).parts) or f.suffix in ('.wav','.mmda','.avi','.mov','.mp4'):
            raise ValueError('Unexpected payload '+str(f))
        if f.suffix in ('.pmx','.vmd') and f.relative_to(root).as_posix() not in ['sample/'+s for s in SAMPLE]:
            raise ValueError('Unexpected asset '+str(f))
        if 'ffmpeg' in f.name.lower() or 'mmdstudio' in f.name.lower():raise ValueError('Unexpected binary')
    with zipfile.ZipFile(archive) as z:
        if z.testzip() is not None:raise ValueError('ZIP verification failed')
        if sorted(z.namelist())!=sorted(root.name+'/'+n for n in inv):raise ValueError('Unexpected members')
        for member in z.infolist():
            if hashlib.sha256(z.read(member)).hexdigest()!=inv[member.filename.split('/',1)[1]]:raise ValueError(member.filename)
    print('Verified',archive.name,len(inv),'files',archive.stat().st_size,'bytes',flush=True)
    return inv
def pack(root):
    path=root.with_suffix('.zip') if '.' not in root.name else root.parent/(root.name+'.zip')
    with zipfile.ZipFile(path,'x',zipfile.ZIP_DEFLATED,compresslevel=7) as z:
        for f in sorted(root.rglob('*')):
            if f.is_file():z.write(f,f.relative_to(root.parent).as_posix())
    inv=verify(root,path)
    return path,inv
def main():
    opt=argparse.ArgumentParser()
    opt.add_argument('--out',type=Path)
    opt.add_argument('--no-source',action='store_true')
    args=opt.parse_args()
    release=(args.out or (ROOT/'build'/'release'/datetime.now().strftime('%Y%m%d-%H%M%S-%f'))).resolve()
    release.mkdir(exist_ok=False,parents=True)
    print('Output',release,flush=True)
    hashes=[]
    for name in ([BIN] if args.no_source else [BIN,SRC]):
        root=release/name
        root.mkdir()
        common(root,name==SRC)
        archive,manifest=pack(root)
        (release/(name+'.files.json')).write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf8')
        hashes.append(hash_file(archive)+'  '+archive.name)
    (release/'SHA256.txt').write_text('\n'.join(hashes)+'\n',encoding='ascii')
    print(*hashes,sep='\n')
if __name__=='__main__':main()
