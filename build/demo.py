"""Original Lumi sample mesh and a short motion designed for interactive tool demonstrations."""
from pathlib import Path
import math, sys, struct as st
import numpy as np
from PIL import Image
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'core'))
import vmdio,engine,pmxio
P=Path('sample');P.mkdir(exist_ok=True)
materials=[
 ('ヘッドフォン','Headphones','8872ef',-1),
 ('顔','Face','fffdfd',0),('眼鏡','Glasses','1c2248',-1),('瞳','Eyes','56ffec',-1),('頬','Cheek','ff83a3',-1),
 ('メタル','Metal','434971',-1),('上着','Jacket','8063ea',1),('ボタン','Button','70e8d6',-1),
 ('手袋','Gloves','f8faff',0),('靴','Shoes','f1f3ff',0),('ブーツ','Boots','504182',-1),
 ('ヘアピン','Hairpin','ffb65b',-1),('口','Mouth','77fff6',-1)]
textures=['Lumi_shell.png','Lumi_coat.png']
# Seamless test maps, bright topcoat and micro-patterned textile.
y,x=np.mgrid[0:128,0:128]
for f,a in zip(textures,[250+4*np.cos(2*np.pi*y/128),251+4*np.sin(2*np.pi*x/8)*np.cos(2*np.pi*y/8)]):
    Image.fromarray(np.uint8(np.repeat(a[...,None],3,axis=2))).save(P/f)

bones=[];ids={};vertices=[];faces=[[] for _ in materials];blinks=[];mouth=[]
def bone(n,parent,x,y,z):
    ids[n]=len(bones);bones.append((n,ids.get(parent,-1),(x,y,z)))
bone('全ての親',None,0,0,0);bone('センター','全ての親',0,5,0)
bone('下半身','センター',0,4.6,0);bone('上半身','センター',0,5,0)
bone('首','上半身',0,7.8,0);bone('頭','首',0,8.3,0)
for name,s in [('左',1),('右',-1)]:
    bone(name+'目','頭',s*1.14,10.72,-2.59)
    bone(name+'腕','上半身',s*2.25,7.05,0)
    bone(name+'ひじ',name+'腕',s*2.73,5.6,0)
    bone(name+'手首',name+'ひじ',s*3.15,4.45,-.12)
    bone(name+'足','下半身',s*1.03,4.35,0)
    bone(name+'ひざ',name+'足',s*1.18,2.9,0)
    bone(name+'足首',name+'ひざ',s*1.2,1.37,0)

def power(v,e):return math.copysign(abs(v)**e,v)
def shape(k,mat,x,y,z,a,b,c,e=.87,r=0,seg=28,rings=18,axis=0):
    base=len(vertices)
    cr,sr=math.cos(r),math.sin(r)
    def rotate(x,y,z):
        if axis==1:return (x,y*cr-z*sr,z*cr+y*sr)
        return (x*cr-y*sr,y*cr+x*sr,z)
    for j in range(rings+1):
        v=-math.pi/2+math.pi*j/rings
        for i in range(seg+1):
            u=2*math.pi*i/seg
            h,t,q=math.cos(v)*math.cos(u),math.sin(v),math.cos(v)*math.sin(u)
            xp,yp,zp=rotate(a*power(h,e),b*power(t,e),c*power(q,e))
            nx,ny,nz=rotate(power(h,2-e)/a,power(t,2-e)/b,power(q,2-e)/c)
            length=math.sqrt(nx*nx+ny*ny+nz*nz)
            if mat==3:blinks.append((len(vertices),0,-yp*.93,0))
            if mat==12:mouth.append((len(vertices),0,yp*3-.13,0))
            vertices.append((x+xp,y+yp,z+zp,nx/length,ny/length,nz/length,i/seg,1-j/rings,ids[k]))
            if i<seg and j<rings:
                f=base+j*(seg+1)+i;g=f+seg+1
                if j:faces[mat].extend([f,g,f+1])
                if j<rings-1:faces[mat].extend([f+1,g,g+1])
def head(*args,**kw):shape('頭',*args,**kw)
# Head, visor, ears, antenna
head(1,0,10.6,0,3.82,2.73,2.43,.62,seg=48,rings=28)
head(0,0,10.55,-1.38,3.49,2.14,1.13,.68,seg=48,rings=26)
head(2,0,10.55,-1.64,3.35,2.0,1.06,.69,seg=48,rings=26)
for s in (-1,1):
    head(3,1.22*s,10.75,-2.693,.30,.64,.126,.81)
    head(4,2.00*s,10.05,-2.55,.338,.128,.105,.72,r=s*.05)
    head(5,3.768*s,10.59,0,.42,1.38,1.35,.69)
    head(0,4.05*s,10.59,0,.56,1.29,1.33,.65)
    head(1,4.49*s,10.59,0,.26,.967,1.02,.65)
    head(7,4.69*s,10.6,0,.136,.55,.55,.91)
for j in range(11):
    h=(j-5)/5
    head(12,.48*h,9.966+.185*h*h,-2.672,.098,.09,.086,seg=10,rings=8)
head(0,0,13.24,0,.58,.32,.61)
head(5,.172,13.93,0,.107,.71,.107,r=-.286)
head(11,.367,14.575,0,.456,.456,.456)
shape('首',5,0,7.96,0,1.1,.631,1.13)
shape('上半身',6,0,6.111,0,2.249,1.912,1.77,.66)
shape('上半身',1,0,6.121,-1.149,1.624,1.266,.732,.73)
shape('上半身',5,0,6.1,-1.837,.734,.712,.142,.8)
shape('上半身',7,0,6.107,-1.951,.531,.509,.126,.8)
shape('下半身',5,0,4.421,0,1.886,.782,1.469,.78)
for n,s in [('右',-1),('左',1)]:
    shape(n+'腕',1,2.339*s,6.998,0,.694,.788,.823)
    shape(n+'腕',5,2.457*s,6.258,0,.571,.908,.564,r=.326*s)
    shape(n+'ひじ',0,2.956*s,5.031,-.081,.717,.843,.753,.784,r=.317*s)
    shape(n+'ひじ',7,3.119*s,4.53,-.108,.692,.153,.722,.84,r=.315*s)
    shape(n+'手首',8,3.288*s,4.031,-.165,.68,.708,.697,r=.18*s)
    shape(n+'手首',8,2.829*s,4.085,-.563,.33,.45,.387,r=-.17*s)
    shape(n+'足',5,1.124*s,3.482,0,.711,.912,.738)
    shape(n+'ひざ',0,1.191*s,2.258,0,.811,1.114,.814,.76)
    shape(n+'ひざ',7,1.191*s,2.652,0,.827,.194,.833,.85)
    shape(n+'足首',9,1.234*s,1.054,-.43,1.08,.915,1.545,.72)
    shape(n+'足首',10,1.234*s,.321,-.43,1.093,.317,1.571,.62)
def pack(fmt,*args):return st.pack('<'+fmt,*args)
def text(s):
    b=s.encode('utf8');return pack('I',len(b))+b
def pair(s,t=''):return text(s)+text(t)
def create(label,scale):
    raw=bytearray(b'PMX '+pack('f9B',2.,8,1,0,4,4,4,4,4,4))
    raw+=pair(label,label)+pair('MMD 工坊 · 原创示例机器人','Procedural example asset for MMD Atelier')
    raw+=pack('i',len(vertices))
    for v in vertices:raw+=pack('8fBif',*[o*scale for o in v[:3]],*v[3:8],0,v[8],1)
    idx=np.array([i for f in faces for i in f],'<u4')
    raw+=pack('i',len(idx))+idx.tobytes()+pack('i',len(textures))+b''.join(text(t) for t in textures)
    raw+=pack('i',len(materials))
    for (name,en,color,tex),ff in zip(materials,faces):
        rgb=[(int(color[i:i+2],16)/255)**2.2 for i in [0,2,4]]
        raw+=pair(name,en)+pack('11fB5fiiBBB',*rgb,1,.135,.135,.15,18,*[c*.50 for c in rgb],15,0,0,0,1,1,tex,-1,0,1,0)+text('')+pack('i',len(ff))
    raw+=pack('i',len(bones))
    for n,par,xyz in bones:
        raw+=pair(n)+pack('3fiiH3f',*[x*scale for x in xyz],par,0,0x1e if par<1 else 0x1a,0,.4,0)
    raw+=pack('i',2)
    for name,en,panel,delta in [('まばたき','blink',2,blinks),('あ','a',3,mouth)]:
        raw+=pair(name,en)+pack('BBi',panel,1,len(delta))
        for i,*xyz in delta:raw+=pack('I3f',i,*[x*scale for x in xyz])
    raw+=pack('i',3)+pair('Root','Root')+pack('BiBi',1,1,0,0)
    raw+=pair('表情','Expression')+pack('BiBiBi',1,2,1,0,1,1)
    raw+=pair('体','Body')+pack('Bi',0,len(bones)-1)+b''.join(pack('Bi',0,i) for i in range(1,len(bones)))
    raw+=pack('ii',0,0)
    pmxio.Model(raw)
    (P/(label+'.pmx')).write_bytes(raw)
scale=1.32
create('Lumi',1);create('Lumi_Ref',scale)
motion=vmdio.Vmd(name='Lumi_Ref')
keys=[]
for i in range(17):
    t=i*15;z=math.sin(i*math.pi/4);w=math.cos(i*math.pi/2)
    def key(n,rot=0,x=0,y=0,offset=(0,0,0)):
        keys.append((n,t,[q*scale for q in offset],engine.turn(np.radians([x,y,rot]))))
    key('センター',offset=(z*.33,.115*(1-w),0))
    key('上半身',-4-4*z,y=-7+7*z)
    key('頭',-5+7*w,x=2+3*z,y=8-9*z)
    key('左腕',82+8*w,x=16,y=2)
    key('左ひじ',38-28*w,x=6)
    key('左手首',8+20*w)
    key('右腕',-15-10*z,x=12);key('右ひじ',-8-9*z,x=6)
    key('右足',-5*z);key('左足',-5*z)
a=np.zeros(len(keys),vmdio.bone)
for j,(n,t,off,q) in enumerate(keys):a[j]['f0']=vmdio.fixed(n);a[j]['f1']=t;a[j]['f2']=off;a[j]['f3']=q
curve=[48]*4+[0]*4+[79]*4+[127]*4
a['f4']=sum([curve[j:]+[0]*j for j in range(4)],[])
motion.arr[0]=a
motion.arr[1]=np.array([(vmdio.fixed('まばたき'),t,v) for t,v in [(0,0),(35,0),(38,1),(40,0),(130,0),(133,1),(136,0),(240,0)]],vmdio.MORPH)
(P/'Step.vmd').write_bytes(motion.checked())
camera=vmdio.Vmd(name='@cam')
scenes=[
    (0,33.5,.45,7.38,0,4,-14,0,30),(34,31.9,.5,7.5,0,3,-4,0,30),(59,33.5,.42,7.3,0,4,7,0,30),
    (60,17.05,.4,10.35,0,0,16,3,29),(106,17.4,.24,10.05,0,0,-9,0,29),(119,18,.24,10,0,0,-9,0,29),
    (120,26.4,1,8.56,0,7,-25,-4,30),(163,26.2,1,8.52,0,2,3,2,30),(179,26.4,1,8.56,0,2,3,2,30),
    (180,33.5,.42,7.38,0,1,22,0,30),(210,34,.37,7.42,0,3,-2,0,30),(240,33.5,.45,7.38,0,4,-14,0,30)]
c=np.zeros(len(scenes),vmdio.cam)
for j,(t,d,x,y,z,r,s,b,a) in enumerate(scenes):
    c[j]['f0']=t;c[j]['f1']=-d*scale;c[j]['f2']=np.array([x,y,z])*scale;c[j]['f3']=np.radians([r,s,b])
vmdio.view(c)[:,32:56]=[38,89,12,115]*6
vmdio.set_angles(c,[r[-1] for r in scenes])
camera.arr[2]=c
(P/'Focus.vmd').write_bytes(camera.checked())
print(len(vertices),'vertices',sum(map(len,faces))//3,'triangles')

