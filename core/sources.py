from pathlib import Path
import re,struct,unicodedata,tempfile,zipfile,shutil,hashlib
import urllib.parse as url,urllib.request as req
ROOT=Path(__file__).parent.resolve()
from common import DATA
CACHE=DATA/'参考模型'
def key(s):return re.sub(r'[\W_]+','',unicodedata.normalize('NFKC',s).casefold())
def motion_name(p):
    with open(p,'rb') as f:h=f.read(54)
    if not h.startswith(b'Vocaloid Motion Data 0002') or len(h)<54:raise ValueError('请选择 VMD 0002 动作')
    if not int.from_bytes(h[50:54],'little'):raise ValueError('这份 VMD 没有骨骼动作，请改选动作文件。')
    raw=h[30:50].split(b'\0')[0]
    s=raw.decode('cp932','ignore').strip()
    if not key(s) or s.startswith('カメラ'):raise ValueError('动作没有有效的原模型名，请手动选择。')
    return s,len(raw)>=19
def names(p):
    with open(p,'rb') as f:
        h=f.read(9)
        if h[:4]!=b'PMX ' or len(h)!=9 or h[8]!=8:raise ValueError('无效的 PMX 头')
        enc=['utf-16le','utf8'][f.read(8)[0]]
        def one():
            n=struct.unpack('<I',f.read(4))[0]
            if n>16384:raise ValueError('模型名过长')
            return f.read(n).decode(enc)
        return one(),one()
def match(motion,folders):
    s,partial=motion_name(motion);q=key(s);hits=[]
    for p in set(p for d in folders if d.is_dir() for p in d.rglob('*.pmx')):
        try:n,e=names(p)
        except (ValueError,OSError,IndexError,struct.error):continue
        keys=list(map(key,[n,e,p.stem]))
        if q==keys[0]:rank=100
        elif len(q)>=3 and partial and keys[0].startswith(q):rank=95
        elif q in keys:rank=85
        elif len(q)>=3 and any(q in k for k in keys):rank=70
        elif len(q)>=3 and any(k in q and len(k)>=4 for k in keys):rank=50
        else:continue
        hits.append((rank,n,p))
    hits.sort(key=lambda i:(-i[0],str(i[2])))
    return s,hits
def unpack(file):
    CACHE.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=CACHE) as tmp:
        tmp=Path(tmp)
        if zipfile.is_zipfile(file):
            with zipfile.ZipFile(file) as z:
                entries=[x for x in z.infolist() if x.filename.lower().endswith('.pmx') and not x.is_dir()]
                if not entries or len(entries)>100 or sum(x.file_size for x in entries)>512*1024**2:raise ValueError('ZIP 需含 1–100 份 PMX，合计不超过 512 MB。')
                for i,x in enumerate(entries):
                    label=x.filename.replace('\\','/').split('/')[-1]
                    if not x.flag_bits&2048:
                        try:label=label.encode('cp437').decode('cp932')
                        except UnicodeError:pass
                    label=re.sub(r'[^\w. -]','_',label)[:84]
                    with z.open(x) as src,(tmp/('%03d_'%i+label+'.pmx' if not label.lower().endswith('.pmx') else '%03d_'%i+label)).open('xb') as dst:shutil.copyfileobj(src,dst)
        else:shutil.copyfile(file,tmp/'model.pmx')
        from pmxio import Model
        for p in tmp.iterdir():Model(p.read_bytes())
        h=hashlib.sha256()
        with open(file,'rb') as f:
            for data in iter(lambda:f.read(1024**2),b''):h.update(data)
        dest=CACHE/h.hexdigest()[:16]
        if not dest.exists():shutil.copytree(tmp,dest)
        return sorted(dest.glob('*.pmx'))
class HttpsOnly(req.HTTPRedirectHandler):
    def redirect_request(self,request,fp,code,msg,headers,newurl):
        if url.urlsplit(newurl).scheme!='https':raise ValueError("下载重定向必须使用 HTTPS")
        return super().redirect_request(request,fp,code,msg,headers,newurl)
def download(link):
    u=url.urlsplit(link)
    if u.scheme!='https' or not u.hostname or u.username or u.password:raise ValueError('请输入 HTTPS 直链')
    with tempfile.TemporaryDirectory() as td:
        file=Path(td)/'source'
        with req.build_opener(HttpsOnly).open(req.Request(link,headers={'User-Agent':'MMD-Fit/2.1'}),timeout=35) as r,file.open('wb') as f:
            if not r.url.startswith('https://') or 'html' in r.headers.get('Content-Type',''):raise ValueError('这是网页，请使用作者提供的 PMX 或 ZIP 直链，或在浏览器下载后导入。')
            for data in iter(lambda:r.read(256*1024),b''):
                if f.tell()+len(data)>512*1024**2:raise ValueError('文件超过 512 MB')
                f.write(data)
        return unpack(file)

