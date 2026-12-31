"""Verified, relocatable Windows x64 Python runtime for the worker. No pip or global install."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import urlopen
from zipfile import ZipFile
import hashlib, sys, time
p=Path(__file__).parent
root=p/'runtime314'
root.mkdir(exist_ok=True)
sources=[
("https://www.python.org/ftp/python/3.14.11/python-3.14.11-embed-amd64.zip","52b9775fe08eb7344068fb2ea161482cd78fdccbbe921603271cd60aaaec5964"),
("https://files.pythonhosted.org/packages/50/e2/7ad17747517e4c813dca78257d6bb593466f8231baf1384bc98d92745edb/pillow-13.0.0-cp314-cp314-win_amd64.whl","f7cbb7a64e7ec664775195e4f81923bc8a93d9451b963f844e59118f63147a7a"),
("https://files.pythonhosted.org/packages/74/e2/494516771374b43060c1b778b371cba53d576abd3aee1275eecd73896e3b/numpy-2.5.5-cp314-cp314-win_amd64.whl","20145b11776d2f7570cd61351b156a51d3a341822282095baa819d87272bc710")]
def obtain(pair):
    url,digest=pair
    dest=p/url.split('/')[-1]
    for run in range(4):
        try:
            if not dest.is_file() or hashlib.sha256(dest.read_bytes()).hexdigest()!=digest:
                with urlopen(url,timeout=65) as f:raw=f.read()
                if hashlib.sha256(raw).hexdigest()!=digest:raise ValueError("Unexpected checksum for "+dest.name)
                dest.write_bytes(raw)
            break
        except Exception as ex:
            if run==3:raise
            print(str(ex),flush=True)
    print('Checked',dest.name,flush=True)
    return dest
for f in ThreadPoolExecutor(3).map(obtain,sources):
    with ZipFile(f) as z:
        for item in z.infolist():
            if '/tests/' in item.filename or item.filename.endswith(('.pdb','.pyi')):continue
            z.extract(item,root if f.suffix=='.zip' else root/'Lib')
(root/'python314._pth').write_text('python314.zip\n.\nLib\n',encoding='ascii')
