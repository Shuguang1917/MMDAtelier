"""Install a verified subset of Material Color Utilities from the pinned npm tarball.
Usage: python build/extract_monet.py build/colors.tgz
"""
import base64,hashlib,posixpath,re,tarfile,sys
from pathlib import Path
url='https://registry.npmjs.org/@material/material-color-utilities/-/material-color-utilities-0.4.0.tgz'
expected='dlq6VExJReb8dhjj3a/yTigr3ncNwoFmL5Iy2ENtbDX03EmNeOEdZ+vsaGrj7RTuO+mB7L58II4LCsl4NpM8uw=='
root=Path(__file__).resolve().parents[1]
src=Path(sys.argv[1])
if base64.b64encode(hashlib.sha512(src.read_bytes()).digest()).decode()!=expected:
    raise SystemExit("Unexpected archive. Use "+url)
out=root/'ui'/'vendor'/'monet'
names=['tonal_spot','expressive','vibrant','neutral','monochrome']
queue=['utils/string_utils.js','hct/hct.js','score/score.js','quantize/quantizer_celebi.js']+['scheme/scheme_'+name+'.js' for name in names]
done=set()
with tarfile.open(src) as tar:
    (root/'licences'/'MaterialColorUtilities.txt').write_bytes(tar.extractfile('package/LICENSE').read())
    while queue:
        name=queue.pop()
        if name in done:continue
        if not re.fullmatch(r'[a-z0-9_]+/[a-z0-9_]+\.js',name):raise ValueError(name)
        done.add(name)
        def fix(m):
            path=m[2]
            if not path.endswith('.js'):path+='.js'
            queue.append(posixpath.normpath(posixpath.join(posixpath.dirname(name),path)))
            return m[1]+path+m[3]
        s=tar.extractfile('package/'+name).read().decode()
        s=re.sub(r"""(\bfrom\s*['"])(\.\.?/[^'"]+)(['"])""",fix,s)
        s=re.sub(r'//# sourceMappingURL=.*','',s).rstrip()
        path=out/name;path.parent.mkdir(exist_ok=True,parents=True)
        path.write_text('// MMD Atelier: browser module paths normalized and source map reference removed.\n'+s+'\n','utf8',newline='\n')
print(len(done),'modules')
