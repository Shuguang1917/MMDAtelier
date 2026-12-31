"""Local workspaces. Documents are inputs, never in-place export targets."""
import os, re, json, io, csv, hashlib, shutil, uuid, math, contextlib
from datetime import datetime
from pathlib import Path
BASE = Path(__file__).resolve().parents[1]
DATA = Path(os.environ.get("ATELIER_DATA", str(Path.home() / "AppData" / "Local" / "MMDAtelier"))).resolve()
CACHE = Path(os.environ.get("ATELIER_CACHE",str(DATA / "preview"))).resolve()
DEFAULT_OUT = Path(os.environ.get("ATELIER_EXPORTS", str(Path.home() / "Documents" / "MMD 工坊导出")))
DEMO = BASE / "sample"
for p in [DATA, CACHE]:
    p.mkdir(parents=True, exist_ok=True)

def bounded(value, low, high, label="数值", integer=False):
    try:
        x = float(value)
    except (ValueError, TypeError):
        raise ValueError(label+"需要填写数字")
    if not math.isfinite(x) or x<low or x>high or (integer and int(x)!=x):
        raise ValueError(f"{label}应为 {low} 至 {high} 之间的"+("整数" if integer else "数值"))
    return int(x) if integer else x

def check_path(value, exts=None, size_mb=512):
    if not value or not isinstance(value,(str,Path)):raise ValueError("请先选择文件")
    p=Path(str(value).strip().strip('"')).expanduser()
    if exts and p.suffix.lower() not in exts.split():
        raise ValueError('需要 '+exts.upper()+' 格式的文件')
    if not p.is_file():raise ValueError('文件不存在或已移动 · '+str(p))
    if p.stat().st_size>size_mb*1024**2:raise ValueError(f"此功能单文件上限 {size_mb} MB")
    return p.resolve()

def safe_basename(s, fallback="导出"):
    s=re.sub(r'[\x00-\x1f<>:"/\\|?*]', '_', str(s)).strip('. ')[:64].strip('. ')
    if not s or s.split('.')[0].upper() in ('AUX','CON','NUL','PRN') or re.match(r'^(?:COM|LPT)\d(?:\.|$)',s,re.I):return fallback
    return s

def below(p,root):
    try:p.resolve().relative_to(root.resolve());return True
    except (ValueError,OSError,RuntimeError):return False

def fingerprint(p):
    s=p.stat()
    return f'{s.st_size}:{s.st_mtime_ns}'

def digest(buf):return hashlib.sha256(buf).hexdigest()

def stamp():
    return datetime.now().strftime('%Y%m%d_%H%M%S_%f')

def table(headers, rows):
    w=io.StringIO(newline='')
    csvout=csv.writer(w)
    csvout.writerow(headers)
    for row in rows:
        csvout.writerow([("'"+s) if isinstance(s,str) and s.lstrip().startswith(('=','+','-','@')) else s for s in row])
    return w.getvalue().encode('utf-8-sig')

def record(p,obj):
    p.parent.mkdir(parents=True,exist_ok=True)
    tmp=p.with_name(p.name+"."+uuid.uuid4().hex+".tmp")
    try:
        with tmp.open('x',encoding='utf8') as f:json.dump(obj,f,ensure_ascii=False,indent=2,allow_nan=False)
        os.replace(str(tmp),str(p))
    finally:
        if tmp.exists():tmp.unlink()

def read_json(p,default=None):
    if not p.is_file():return default
    with p.open(encoding='utf-8-sig') as f:return json.load(f)

class Output:
    def __init__(self,out,title):
        self.root=(Path(out) if out else DEFAULT_OUT).expanduser().resolve()
        if below(self.root,CACHE):raise ValueError("请选择预览缓存之外的输出目录")
        self.root.mkdir(exist_ok=True,parents=True)
        self.path=self.root/(safe_basename(title)+'_'+stamp())
        self.tmp=self.root/('.atelier-'+uuid.uuid4().hex)
    def __enter__(self):
        self.tmp.mkdir()
        return self.tmp
    def __exit__(self,typ,exc,tb):
        try:
            if not typ:self.tmp.rename(self.path)
        finally:
            if self.tmp.exists() and self.tmp.parent==self.root and self.tmp.name.startswith('.atelier-'):
                shutil.rmtree(self.tmp,ignore_errors=True)
    def result(self,**more):
        return dict(folder=str(self.path),files=[f.name for f in self.path.iterdir() if f.is_file()],**more)

def summary(p):
    return {"path":str(p),"name":p.name,"stamp":fingerprint(p),"size":p.stat().st_size}

def template_example():
    keys={"target":"Lumi.pmx","source":"Lumi_Ref.pmx","motion":"Step.vmd","camera":"Focus.vmd"}
    return {k:str(DEMO/f) for k,f in keys.items()}

