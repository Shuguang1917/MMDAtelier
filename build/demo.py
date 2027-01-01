"""Generate Lumi, an original rigged cel-shaded character and camera demo.
Local coordinates use PMX conventions (front faces -Z). No external art assets.
"""
from pathlib import Path
import math, sys, struct as st
from math import sin,cos,pi,exp,sqrt
import numpy as np
from PIL import Image
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'core'))
import vmdio,engine,pmxio
P=Path('sample');P.mkdir(exist_ok=True)
T=2*pi
textures=['Lumi_shell.png','Lumi_coat.png']
# The first atlas packs a soft cheek tint, iris and two-tone hair sheen.
def rgb(s):return np.array([int(s[i:i+2],16) for i in [0,2,4]],float)
def mix(a,b,k):
    t=np.clip(k,0,1)[...,None]
    return a*(1-t)+b*t
def atlas():
    y,x=np.mgrid[0:1024,0:1024]/1023.
    u=(x-.5)*T
    v=14.96-3.16*(y-.01)/.46
    cheeks=np.exp(-((abs(u)-.59)/.27)**2-((v-12.68)/.19)**2)
    img=mix(rgb('ffeadc'),rgb('fc967f'),.58*cheeks+.32*np.exp(-(u/.115)**2-((v-12.64)/.13)**2))
    img=mix(img,rgb('e8a29e'),.26*np.exp(-((v-13.44)/.22)**2))
    # Painted iris bands, broken radial striations, crescent and glints.
    a,b=(x-.25)/.226,(y-.747)/.225
    r=np.hypot(a,b);angle=np.arctan2(b,a)
    iris=mix(rgb('38213e'),rgb('b04450'),b+.6)
    iris=mix(iris,rgb('ffb868'),(b+.12)*1.15)
    rays=np.sin(angle*29)*.5+.3*np.cos(angle*51)+.17*np.sin(angle*86)
    iris+=rays[...,None]*np.clip((b+.4)*7,0,1)[...,None]*10
    iris=mix(iris,rgb('511f40'),np.clip((r-.82)*7,0,1))
    iris=mix(iris,rgb('211b38'),(b<-.46+.18*a*a)*.64)
    iris=mix(iris,rgb('34203b'),np.clip((.43-np.hypot(a*1.28,b+.04))*45,0,1))
    iris=mix(iris,rgb('ffeca6'),(abs(r-.73)<.04)&(b>.44)&(a>-.44))
    for px,py,size,c in [(-.46,-.49,.215,'fffef4'),(.5,.37,.099,'fffafa'),(-.13,-.59,.054,'ffdab4'),(-.59,.38,.077,'ffcf90'),(.01,.56,.07,'fff8df')]:
        iris=mix(iris,rgb(c),np.hypot(a-px,b-py)<size)
    img=np.where(((x<.5)&(y>.5))[...,None],iris,img)
    d=(x-.52)/.46;h=(y-.515)/.47
    hair=mix(rgb('40627c'),rgb('71aebb'),.42+.65*np.sin(h*pi))
    hair=mix(hair,rgb('31425e'),np.maximum(h-.61,0)*1.3+np.maximum(abs(d-.49)-.32,0)*1.65)
    k=h-.043*np.sin(d*4)-.04*np.sin(d*2)
    hair=mix(hair,rgb('ace3df'),((k>.27)&(k<.334+.017*np.cos(20*d))&((d<.63)|(d>.71)))*.66)
    hair=mix(hair,rgb('d6ffec'),((d>.26)&(d<.46)&(k>.285)&(k<.312))*.52)
    hair=mix(hair,rgb('3c526e'),(d>.84)*.44)
    img=np.where(((x>.5)&(y>.5))[...,None],hair,img)
    Image.fromarray(np.uint8(img.clip(0,255))).save(P/textures[0])
    y,x=np.mgrid[0:256,0:256]/255.
    cloth=247+3*np.cos(2*pi*x*8)*np.sin(2*pi*y*8)+5*np.cos(4*pi*y)
    Image.fromarray(np.uint8(np.repeat(cloth[...,None],3,axis=2))).save(P/textures[1])
atlas()
# name, English, base sRGB, texture slot, edge scale
materials=[
 ('髪','Hair','ffffff',0,.68),('顔','Face','ffffff',0,.53),
 ('白目','Sclera','fff9f4',-1,0),('瞳','Iris','ffffff',0,0),
 ('まつげ','Lashes','432439',-1,0),('肌','Skin','ffe0cd',-1,.47),
 ('ブラウス','Blouse','fff7e9',1,.55),('襟','Sailor collar','303954',-1,.55),
 ('リボン','Ribbon','b94558',-1,.48),('スカート','Pleats','37405c',1,.5),
 ('ソックス','Socks','423852',-1,.44),('靴','Boots','363042',-1,.6),
 ('金具','Brass','ffcd78',-1,.24),('髪裏','Hair shadow','354962',-1,.6),
 ('飾り','Sea glass','60d2c7',-1,.28),('口','Lip','ad4552',-1,0),
 ('髪飾り','Bow highlight','f37e77',-1,.23),('ライン','Piping','fff2de',-1,0),
 ('眉','Brows','684251',-1,0),('影','Ink','442b45',-1,0),
 ('袖口','Cuffs','496380',-1,.37),('髪筋','Loose hair','628ea1',-1,.46),
 ('裏地','Lining','793650',-1,.3),('頬','Blush','ea9587',-1,0)]
bones=[];ids={};vertices=[];faces=[[] for _ in materials]
morphs={'まばたき':[], 'あ':[], '笑い':[], 'ウィンク':[], 'にこり':[]}
def bone(n,parent,x,y,z):
    ids[n]=len(bones);bones.append((n,ids.get(parent,-1),(x,y,z)))
def pos(k):return np.array(bones[ids[k]][2],float)
def norm(v):
    return v/max(1.e-10,np.linalg.norm(v))
sides=[('右',-1),('左',1)]
bone('全ての親',None,0,0,0);bone('センター','全ての親',0,7.8,0)
bone('下半身','センター',0,7.7,0);bone('上半身','センター',0,8.0,0)
bone('上半身2','上半身',0,9.5,0);bone('首','上半身2',0,11.35,0)
bone('頭','首',0,11.95,0);head='頭';top='上半身2';waist='上半身';hip='下半身'
for n,s in sides:
    bone(n+'目',head,s*.557,13.02,-1.01)
    bone(n+'肩',top,s*.37,11.22,0)
    bone(n+'腕',n+'肩',s*1.30,10.93,0)
    bone(n+'ひじ',n+'腕',s*3.08,9.85,.035)
    bone(n+'手首',n+'ひじ',s*4.67,8.88,-.08)
    bone(n+'足',hip,s*.607,7.44,0)
    bone(n+'ひざ',n+'足',s*.64,4.12,-.12)
    bone(n+'足首',n+'ひざ',s*.62,.91,0)
    bone(n+'つま先',n+'足首',s*.62,.31,-1.01)
def add(k,m,p,no,uv=(.5,.5),weight=None):
    vertices.append((*p,*no,*uv,ids[k],weight))
    return len(vertices)-1
def patch(k,m,points,*,uv=None,back=False,normal=None,weight=None,wrap=False):
    p=np.array(points,float)
    rows,cols=p.shape[:2]
    dx=np.gradient(p,axis=1);dy=np.gradient(p,axis=0)
    if wrap:dx[:,0]=dx[:,-1]=p[:,1]-p[:,-2]
    nm=np.cross(dy,dx)*(-1 if back else 1)
    nm/=np.maximum(1e-12,np.linalg.norm(nm,axis=2,keepdims=True))
    start=len(vertices)
    for j in range(rows):
        for i in range(cols):
            u=i/(cols-1);v=j/(rows-1)
            xyz=p[j,i];nor=normal(u,v,xyz) if normal else nm[j,i]
            if abs(nor[0])+abs(nor[1])+abs(nor[2])<.5:nor=(0,0,-1)
            add(k,m,xyz,nor,uv(u,v,xyz) if uv else (u,v),weight(v) if weight else None)
            if i+1<cols and j+1<rows:
                a=start+i+j*cols;b=a+cols
                faces[m].extend([a,a+1,b,a+1,b+1,b] if back else [a,b,a+1,a+1,b,b+1])
    return range(start,len(vertices))
def loft(k,m,sections,seg=32,**kw):
    # y, width, depth, x0, z0, optional pleat amplitude
    p=[]
    for y,w,d,x,z,*pleat in sections:
        row=[]
        for t in np.linspace(-pi,pi,seg+1):
            r=1+(pleat[0] if pleat else 0)*(.84*cos(16*t)+.28*sin(32*t))
            row.append((x+w*sin(t)*r,y,z-d*cos(t)*r))
        p.append(row)
    return patch(k,m,p,wrap=True,**kw)
def oval(k,m,c,r,seg=16,n=10,**kw):
    x,y,z=c;rx,ry,rz=r
    return loft(k,m,[(y+ry*sin(a),rx*cos(a),rz*cos(a),x,z) for a in np.linspace(-1.568,1.568,n+1)],seg,**kw)
def path(points,sub=4):
    p=np.array(points,dtype=float);pts=np.vstack([p[0],p,p[-1]])
    result=[]
    for j in range(1,len(pts)-2):
        a,b,c,d=pts[j-1:j+3]
        for t in np.arange(sub)/sub:
            result.append(b+.5*t*((c-a)+t*((2*a-5*b+4*c-d)+t*(-a+3*b-3*c+d))))
    return np.vstack([result,p[-1]])
def tube(k,m,pts,seg=10,sub=3,ref=(0,0,-1),**kw):
    # Each control point has position, width, and optional depth.
    p=path(pts,sub);rows=[]
    for j,row in enumerate(p):
        d=norm(p[min(j+1,len(p)-1),:3]-p[max(0,j-1),:3])
        u=norm(np.cross(ref,d));v=norm(np.cross(d,u))
        w,h=max(.001,row[3]),max(.001,row[-1])
        rows.append([row[:3]+u*cos(t)*w+v*sin(t)*h for t in np.linspace(-pi,pi,seg+1)])
    return patch(k,m,rows,wrap=True,back=True,**kw)
def line(k,m,pts,w=.016,seg=6,sub=3):
    return tube(k,m,[(*v,w) for v in pts],seg,sub)
def star(k,m,x,y,z,scale,rot=0,points=4):
    # Tiny folded stars, visible from oblique angles too.
    ring=[]
    for i in range(2*points+1):
        a=rot+pi*i/points;r=scale*(1 if i%2==0 else .38)
        ring.append((x+r*sin(a),y+r*cos(a),z))
    patch(k,m,[[(x,y,z-scale*.36)]*len(ring),ring],back=False)


# A deliberately flatter front plane keeps the features in view at three quarters.
face=np.array([
    (11.78,.055,.065,-.60),(11.84,.28,.325,-.485),(11.98,.58,.643,-.278),
    (12.19,.872,.825,-.18),(12.42,1.08,1.001,-.067),(12.63,1.185,1.09,-.013),
    (12.92,1.232,1.128,.005),(13.33,1.277,1.166,.025),(13.77,1.295,1.17,.052),
    (14.1,1.216,1.121,.065),(14.4,1.059,.976,.074),(14.63,.845,.783,.075),
    (14.84,.494,.459,.075),(14.96,.012,.012,.075)])
def fz(x,y):
    w,d,z=[np.interp(y,face[:,0],c) for c in face.T[1:]]
    return z-d*sqrt(max(.003,1-(x/w)**2))
def fno(u,v,p):return norm(np.array([.36*p[0],.115*(p[1]-13),-1.]))
loft(head,1,[(y,w,d,0,z) for y,w,d,z in face],72,uv=lambda u,v,p:(u,.01+.46*(14.96-p[1])/3.16),normal=fno)
for n,s in sides:
    oval(head,5,(s*1.193,12.765,0),(.197,.313,.157))
    oval(head,23,(s*1.27,12.78,-.121),(.088,.186,.056),12,7)
    oval(head,12,(s*1.287,12.51,-.091),(.064,.064,.066),10,6)
    line(head,12,[(s*1.29,12.5,-.09),(s*1.32,12.23,-.086)],.013)
    star(head,14,s*1.33,12.19,-.094,.149,.12*s)
    cx=s*.557;cy=13.02
    def blink(index,thick=0,dist=.024):
        for i in index:
            x,y,z=vertices[i][:3]
            u=(x-cx)*s/.42
            for label in (['まばたき','笑い']+(['ウィンク'] if s==1 else [])):
                nya=label=='笑い'
                h=cy+(-.153+.082*u*u if not nya else .035-.148*u*u)+.037*u
                yy=h+thick*(y-cy-.22)
                morphs[label].append((i,0,yy-y,fz(x,yy)-dist-z))
    def limits(u):
        x=s*(.557+.413*u)
        a=max(0,1-u*u)**.59
        return x,cy+.057*u+.014-.235*a,cy+.057*u+.014+.224*a
    def fp(x,y,d):return (x,y,fz(x,y)-d)
    white=[]
    for v in np.linspace(0,1,10):
        row=[]
        for u in np.linspace(-1,1,29):
            x,a,b=limits(u)
            row.append(fp(x,a+(b-a)*v,.017))
        white.append(row)
    blink(patch(head,2,white,normal=fno,back=s<0),0,.008)
    iris=[]
    for v in np.linspace(0,1,19):
        row=[]
        for u in np.linspace(-1,1,25):
            x=cx+.235*u
            _,a,b=limits((s*x-.557)/.413)
            height=.277*sqrt(max(0,1-u*u))
            lo=max(a,cy+.013-height);hi=min(b,cy+.013+height)
            row.append(fp(x,lo+v*(hi-lo),.039))
        iris.append(row)
    blink(patch(n+'目',3,iris,uv=lambda u,v,p:(.25+.226*(p[0]-cx)/.235,.747-.225*(p[1]-cy-.013)/.277),normal=fno),0,.009)
    # Multi-point brush stroke at the outer corner of each eye.
    lashes=[]
    for v in [0,.45,1]:
        row=[]
        for u in np.linspace(-1,1,27):
            x,a,b=limits(u)
            y=b-.011-.032*(u>0)*u**3+v*(.011+.082*(.5+.5*u)**.64+.024*cos(u*pi*.5))
            row.append(fp(x,y,.061))
        lashes.append(row)
    blink(patch(head,4,lashes,normal=fno,back=s<0),.63,.049)
    def stroke(m,coords,depth=.057):
        p=path(coords,4)
        return patch(head,m,[[fp(s*x,y+v*w,depth) for x,y,w in p] for v in [-.5,.5]],normal=fno,back=s<0)
    for coords in [[(.825,13.273,.026),(.949,13.215,.142),(1.068,13.295,0)],
                   [(.932,13.126,.083),(1.006,13.143,.075),(1.08,13.194,0)],
                   [(.94,13.077,.046),(1.,13.094,.034),(1.044,13.117,0)]]:
        blink(stroke(4,coords,.066),.49,.055)
    lower=[(*limits(u)[:2],.004+.02*(u-.23)) for u in np.linspace(.23,.98,9)]
    blink(stroke(4,[(abs(x),y,w) for x,y,w in lower]),.09,.036)
    stroke(18,[(.222,13.449,.008),(.489,13.523,.055),(.708,13.532,.046),(.921,13.471,.003)])
    for j in range(3):
        x=.643+j*.064
        stroke(23,[(x,12.58+j*.014,.002),(x+.037,12.663+j*.014,.017),(x+.048,12.682+j*.014,.002)],.012)
# Small lip arcs and a curved animated mouth.
nose=patch(head,23,[[fp(x,y,d) for x,y,d in row] for row in [
    [(-.031,12.6,.011),(.003,12.58,.053),(.066,12.615,.012)],
    [(-.019,12.65,.011),(.003,12.675,.071),(.048,12.652,.013)]]],normal=fno)
for m,v0,v1 in [(15,-1,.4),(19,.4,1)]:
    arc=[]
    for v in np.linspace(v0,v1,4):
        row=[]
        for u in np.linspace(-1,1,21):
            x=.202*u;y=12.295+.05*u*u+.008*u+.019*v*sqrt(1-u*u)
            row.append(fp(x,y,.021))
        arc.append(row)
    for i in patch(head,m,arc,normal=fno):
        x,y,z=vertices[i][:3];u=x/.202
        v=(y-12.295-.05*u*u-.008*u)
        for label,d,dx in [('あ',v*6-.051*(1-u*u),-.19*x),('にこり',.043*u*u,.16*x)]:
            morphs[label].append((i,dx,d,fz(x+dx,y+d)-.023-z))


# Bob, overlapping swept bangs, long side ponytail and an asymmetrical ribbon.
cap=[]
for v in np.linspace(0,1,17):
    row=[]
    for u in np.linspace(-pi,pi,65):
        length=1.268+.993*(1-np.clip((cos(u)-.28)/.58,0,1))
        a=.002+length*(1-v)
        row.append((1.404*sin(a)*sin(u),13.44+1.78*cos(a),.115-1.405*sin(a)*cos(u)))
    cap.append(row)
def huv(u,v,p):return (.52+.46*np.clip(2*u-1,0,1),.515+.47*v)
patch(head,0,cap,wrap=True,uv=lambda u,v,p:(.535+.412*u,.516+.39*(1-v)))
def hair(controls,m=0,k=head,seg=12,**kw):
    return tube(k,m,controls,seg,4,uv=huv,**kw)
# Opaque back layer helps the bob retain its silhouette from the side.
for s in (-1,1):
    for i in range(7):
        a=.19+i*.25
        x=s*sin(a);z=cos(a)
        hair([(x*.43,15.036,z*.41+.061,.245,.15),(x*1.07,14.513,z*1.12+.096,.367,.218),
              (x*1.26,13.42,z*1.29+.1,.39,.257),(x*1.251,12.41,z*1.25+.21,.316,.223),
              (x*(1.292+.046*cos(3*i)),11.84+.13*sin(i),z*1.28+.062,.243,.134),
              (x*(1.48-.26*sin(i)),11.48+.16*cos(i),z*1.23-.08,.007,.006)],13 if i%3==0 else 0)
    def sweep(ctrl,m=0):hair([(s*x,y,z,w,d) for x,y,z,w,d in ctrl],m)
    sweep([(.14,15.111,-.17,.12,.06),(.887,14.79,-.716,.394,.201),
           (1.247,14.006,-.519,.354,.233),(1.446,13.148,-.325,.248,.157),
           (1.495,12.139,-.315,.157,.124),(1.763,11.795,-.416,.003,.003)])
    sweep([(.235,15.066,-.186,.155,.071),(.98,14.434,-.736,.379,.182),
           (1.249,13.543,-.693,.244,.123),(1.174,12.71,-.697,.193,.111),
           (1.101,12.183,-.789,.145,.095),(.771,11.874,-.879,.005,.003)])
    sweep([(1.043,14.476,-.545,.084,.061),(1.297,13.852,-.716,.136,.075),
           (1.285,12.937,-.746,.105,.054),(1.29,12.381,-.797,.082,.061),
           (1.515,12.009,-.773,.004,.003)])
    sweep([(.99,14.246,-.82,.034,.027),(1.13,13.438,-.898,.095,.075),
           (1.091,12.806,-.879,.082,.053),(.917,12.509,-.833,.004,.003)])
    sweep([(1.151,13.421,-.81,.009,.005),(1.244,12.383,-.828,.026,.023),
           (.926,11.945,-.91,.014,.012),(.827,11.837,-.914,.001,.001)],21)
hair([(-.17,15.081,-.163,.155,.125),(-.568,14.676,-.822,.344,.17),
      (-.981,14.163,-.9,.327,.146),(-1.093,13.572,-.806,.205,.133),
      (-1.096,13.197,-.856,.1,.058),(-.978,12.945,-.91,.005,.005)])
hair([(-.21,15.123,-.153,.154,.158),(-.336,14.81,-.743,.356,.188),
      (-.61,14.156,-1.144,.344,.14),(-.74,13.677,-1.113,.244,.117),
      (-.986,13.43,-1.006,.004,.005)])
hair([(-.169,15.128,-.14,.149,.091),(.319,14.818,-.752,.349,.187),
      (.737,14.235,-1.028,.324,.14),(.931,13.784,-1.066,.239,.113),
      (1.142,13.499,-.916,.001,.002)])
hair([(-.13,15.188,-.136,.12,.063),(.16,14.809,-.79,.337,.184),
      (.446,14.231,-1.225,.314,.149),(.61,13.819,-1.205,.172,.081),
      (.88,13.56,-1.109,.003,.003)])
hair([(-.19,15.114,-.19,.144,.127),(-.03,14.758,-.897,.331,.156),
      (.204,14.181,-1.298,.298,.123),(.304,13.757,-1.31,.158,.067),
      (.205,13.48,-1.244,.004,.004)])
hair([(-.17,15.142,-.178,.135,.116),(-.296,14.761,-.89,.288,.151),
      (-.332,14.183,-1.288,.32,.16),(-.193,13.669,-1.312,.224,.115),
      (.033,13.158,-1.264,.003,.004)])
hair([(-.113,15.101,-.302,.069,.071),(-.129,14.591,-1.119,.135,.121),
      (.072,14.01,-1.402,.117,.051),(.168,13.78,-1.362,.066,.046),
      (.101,13.427,-1.294,.003,.003)])
# Fine flyaways and barrettes.
hair([(-.445,14.335,-1.347,.024,.024),(-.47,13.826,-1.298,.045,.021),
      (-.693,13.5,-1.17,.008,.004),(-.787,13.395,-1.112,.002,.001)],21)
hair([(-.217,15.089,-.05,.037,.046),(-.303,15.483,-.132,.082,.061),
      (-.686,15.588,-.168,.037,.026),(-.967,15.356,-.155,.002,.002)])
for j in [0,1]:
    line(head,12,[(-1.303,13.844+j*.145,-.872),(-1.081,13.919+j*.145,-1.108),(-.909,13.982+j*.145,-1.211)],.034,8)
star(head,12,-.91,14.046,-1.226,.169,.3)
star(head,17,-1.294,13.908,-.901,.092,.1)
# Simulated tail, with lower strands sharing the joint across the bend.
bone('髪飾りA',head,1.315,14.196,.408)
bone('髪飾りB','髪飾りA',2.083,12.042,.618)
for i in range(5):
    a=i*pi*.4;w=cos(a);d=sin(a)
    hair([(1.299,14.26,.398,.137,.1),(1.895+.147*w,14.15,.494+.189*d,.29,.26),
          (2.228+.321*w,13.233,.536+.251*d,.34,.318),(2.083+.328*w,12.042,.618+.306*d,.306,.282),
          (1.89+.269*w,10.925,.984+.325*d,.252,.238),(2.143+.211*w,10.115+.222*d,1.121+.231*d,.193,.176),
          (2.772+.205*w+.164*d,9.94+.263*d,1.247+.244*d,.005,.005)],
          0 if i!=2 else 13,'髪飾りA',weight=lambda v:(ids['髪飾りB'],max(0,min(1,(.5625-v)*8))))
def bow(k,m,c,f=1,angle=0):
    # Folded fabric with a contrasting lining and a faceted jewel setting.
    def xyz(x,y,z):
        return c+f*np.array([x*cos(angle)-y*sin(angle),x*sin(angle)+y*cos(angle),z])
    for s in [-1,1]:
        for mat,side in [(m,1),(22,-1)]:
            rows=[]
            for v in np.linspace(-1,1,9):
                rows.append([xyz(s*(.07+.671*u+.05*u*cos(v*1.95)),.152*u+(.115+.241*u)*v,
                                 -.07-.153*sin(pi*u)*side+.046*cos(v*5.5)*(1-u)) for u in np.linspace(0,1,9)])
            patch(k,mat,rows,back=s*side<0)
        line(k,16,[xyz(s*(.07+.671*u-.016*u),.152*u+.928*(.115+.241*u),-.079-.169*sin(pi*u)) for u in np.linspace(.2,1,6)],.021*f,6,2)
    oval(k,m,xyz(0,0,-.088),(.162*f,.211*f,.144*f))
    oval(k,12,xyz(0,0,-.212),(.124*f,.159*f,.058*f),12,7)
    oval(k,14,xyz(0,0,-.25),(.099*f,.126*f,.047*f),12,7)
    oval(k,17,xyz(-.032,.056,-.288),(.022*f,.027*f,.015*f),8,4)
bow(head,8,np.array([1.47,14.381,-.776]),1.196,-1.14)
for j in range(2):
    tube(head,8,[(1.543,14.262,-.779,.128,.047),(1.683+j*.31,13.814,-.628+j*.136,.158,.039),
                 (1.665+j*.608,13.546+j*.078,-.52+j*.121,.172,.032),(1.634+j*.778,13.017+j*.645,-.423+j*.237,.089,.032)])
star(head,12,1.654,13.209,-.532,.112,.3)


# Marine jacket, double piping, burgundy neckerchief, accordion skirt.
def blend(k,v0,v1):
    return lambda v:(ids[k],float(np.clip((v1-v)/(v1-v0),0,1)))
loft('首',5,[(10.89,.445,.466,0,0),(11.35,.318,.336,0,.014),(11.86,.333,.336,0,.033),
            (12.304,.433,.433,0,.033)],weight=blend(head,.46,.93))
loft(waist,6,[(7.962,1.019,.622,0,0),(8.383,.974,.623,0,-.029),
              (8.77,.956,.639,0,-.035),(9.394,1.031,.702,0,-.051),
              (9.96,1.16,.803,0,-.086),(10.43,1.219,.701,0,-.035),
              (10.891,1.337,.57,0,-.016),(11.093,1.194,.489,0,-.041),
              (11.334,.392,.369,0,.003)],weight=blend(top,.22,.545))
loft(top,7,[(10.925,1.555,.694,0,-.022),(11.143,1.315,.615,0,-.036),
            (11.333,.594,.45,0,0),(11.442,.418,.388,0,0)])
for s in [-1,1]:
    collar=[[(s*.067,10.178,-.957),(s*.317,10.231,-.944),(s*.743,10.449,-.798),(s*1.161,10.742,-.592),(s*1.587,10.892,-.253)],
            [(s*.098,10.246,-.962),(s*.339,10.448,-.824),(s*.662,10.765,-.697),(s*.946,10.988,-.612),(s*1.184,11.134,-.339)],
            [(s*.043,10.302,-.962),(s*.197,10.58,-.814),(s*.328,10.91,-.717),(s*.398,11.144,-.587),(s*.432,11.381,-.317)]]
    patch(top,7,collar,back=s<0)
    for f,w in [(.19,.023),(.42,.011)]:
        line(top,17,[p+[0,0,-.026] for p in ((1-f)*np.array(collar[0])+f*np.array(collar[1]))],w)
    tube(top,8,[(s*.035,10.282,-.934,.125,.049),(s*.192,9.986,-1.017,.171,.046),
               (s*.314,9.641,-.939,.144,.043),(s*.494,9.236-.134*s,-.832,.159,.042)],10)
    star(top,12,s*.424,9.387-.108*s,-.925,.063,.22*s)
    line(waist,20,[(s*.673,8.45,-.532),(s*.755,8.987,-.515),(s*.804,9.435,-.557)],.018)
bow(top,8,np.array([0,10.271,-.942]),.887,-.056)
for y in [9.604,9.147,8.699]:
    oval(waist if y<9.3 else top,12,(0,y,-.779-.134*(y-9.15)),(.063,.063,.038),12,6)
def ring(m,b,t,wb,wt,db,dt,pleat=0,seg=128):
    loft(hip,m,[(b,wb,db,0,0,pleat),(t,wt,dt,0,0,pleat)],seg)
loft(hip,22,[(5.312,1.973,1.58,0,0,.034),(5.464,1.894,1.54,0,0,.037),
            (6.748,1.621,1.077,0,0,.027),(7.818,1.124,.715,0,0,0)],96)
loft(hip,9,[(5.451,2.045,1.685,0,0,.062),(5.772,1.974,1.584,0,0,.059),
           (6.252,1.838,1.409,0,0,.05),(7.09,1.576,1.082,0,0,.038),
           (7.676,1.306,.852,0,0,.02),(8.132,1.071,.678,0,0,.003)],160)
ring(8,5.447,5.565,2.067,2.042,1.706,1.668,.062,160)
ring(12,5.656,5.699,2.022,2.013,1.641,1.631,.061,160)
ring(17,5.772,5.806,1.993,1.984,1.604,1.596,.059,160)
ring(7,7.903,8.384,1.218,1.02,.803,.711,0,48)
ring(12,8.293,8.326,1.072,1.059,.757,.75,0,48)
ring(8,7.942,8.058,1.224,1.168,.822,.791,0,48)
oval(hip,12,(0,8.117,-.797),(.192,.194,.063))
oval(hip,14,(0,8.117,-.845),(.137,.14,.049))
star(hip,17,0,8.126,-.888,.085)
line(hip,12,[(.085,8.056,-.837),(.512,7.637,-.866),(.996,7.442,-.726),(1.201,7.848,-.422)],.018)
star(hip,12,1.016,7.381,-.748,.151,.26)
# Arms. A common elbow seam is shared by the two sleeve panels.
for n,s in sides:
    a,e,w=n+'腕',n+'ひじ',n+'手首'
    A,E,W=pos(a),pos(e),pos(w)
    def shell(k,m,start,end,profile,**kw):
        tube(k,m,[(*(start+(end-start)*u),r) for u,r in profile],16,2,**kw)
    oval(a,6,A,(.477,.452,.457),16,12,weight=lambda v:(ids[n+'肩'],.67))
    shell(a,6,A,E,[(-.109,.292),(.025,.445),(.244,.424),(.713,.341),(.917,.37),(1.07,.317)],
          weight=blend(e,.811,1.251))
    shell(a,7,A,E,[(.212,.448),(.357,.432)])
    shell(a,12,A,E,[(.304,.446),(.328,.444)])
    oval(e,6,E,(.351,.36,.343),16,10,weight=lambda v:(ids[a],.5))
    shell(e,6,E,W,[(-.096,.302),(.091,.335),(.314,.361),(.486,.426),(.631,.459),(.748,.428),(.796,.341),(.874,.29)],
          weight=lambda v:(ids[a],min(1,.54+2.6*v)))
    shell(e,7,E,W,[(.743,.378),(.815,.346),(.95,.301),(1.012,.314),(1.019,.165)])
    shell(e,12,E,W,[(.816,.361),(.844,.353)])
    shell(e,17,E,W,[(.941,.321),(.975,.325)])
    oval(e,12,W+.289*(E-W)/1.9+[0,0,-.341],(.064,.064,.043),10,5)
    # Palm, thumb and the four separate articulated finger chains.
    axis=norm(W-E);side=norm(np.array([s*.517,.861,0]));front=np.array([0.,0.,-1.])
    def pt(u,v=0,d=0):return W+axis*u+side*v+front*d
    tube(w,5,[(*pt(u,v),r,h) for u,v,r,h in [(-.147,0,.168,.126),(.074,0,.155,.134),(.238,.014,.213,.127),(.406,.009,.228,.106),(.518,0,.16,.069)]],16,3)
    for j,(finger,length) in enumerate([('小指',.34),('薬指',.431),('中指',.483),('人指',.434),('親指',.367)]):
        thumb=j==4
        off=(j-1.5)*.107 if not thumb else .132
        spread=(j-1.5)*.071 if not thumb else .226
        start=.436 if not thumb else .173
        r=.052 if not thumb else .081
        def knuckle(f):return pt(start+length*f,off+spread*f,.017+.062*f*f if not thumb else .053+.068*f)
        parent=w
        for l,(f,g) in enumerate([(.0,.42),(.42,.733),(.733,1)]):
            k=n+finger+'０１２３'[l+(0 if thumb else 1)]
            bone(k,parent,*knuckle(f))
            rad=r*(1-.117*l)
            u=knuckle(f);v=knuckle(g)
            shell(k,5,u,v,[(-.09,rad),(1,rad*.91)])
            oval(k,5,u,(rad*1.067,)*3,10,6)
            if l==2:oval(k,5,v,(rad*.93,)*3,10,6)
            parent=k
    # Opaque tights and short boots with contrasting trim and cross lacing.
    leg,knee,ankle=n+'足',n+'ひざ',n+'足首'
    L,K,F=pos(leg),pos(knee),pos(ankle)
    shell(leg,10,L,K,[(-.14,.435),(.014,.556),(.269,.52),(.64,.447),(.934,.356),(1.055,.348)],weight=blend(knee,.785,1.176))
    oval(knee,10,K,(.348,.36,.355))
    shell(knee,10,K,F,[(-.063,.332),(.068,.341),(.355,.402),(.725,.269),(1,.223)])
    shell(knee,20,K,F,[(.579,.373),(.623,.369),(.682,.342)])
    shell(knee,17,K,F,[(.628,.378),(.651,.369)])
    x=s*.62
    loft(ankle,11,[(.146,.413,.892,x,-.459),(.328,.42,.888,x,-.454),(.476,.394,.833,x,-.408),
                    (.628,.372,.595,x,-.235),(.918,.339,.41,x,-.045),(1.32,.364,.381,x,-.02),
                    (1.586,.418,.432,x,-.045)],24)
    loft(ankle,22,[(.042,.424,.914,x,-.461),(.19,.437,.92,x,-.466),(.225,.428,.908,x,-.46)],24)
    loft(ankle,8,[(1.491,.421,.438,x,-.045),(1.632,.443,.451,x,-.045)],24)
    loft(ankle,12,[(1.487,.425,.443,x,-.045),(1.514,.431,.452,x,-.045)],24)
    for j in range(3):
        for sign in [-1,1]:
            y=.839+j*.185
            line(ankle,17,[(x-sign*.186,y,-.453), (x,y+.082,-.497),(x+sign*.186,y+.169,-.45)],.023)
    star(ankle,12,x+s*.265,1.464,-.391,.123,-.3*s)


ik={}
for n,s in sides:
    heel=n+'足ＩＫ';tip=n+'つま先ＩＫ'
    bone(heel,'全ての親',*pos(n+'足首'))
    bone(tip,heel,*pos(n+'つま先'))
    ik[heel]=(n+'足首',[(n+'ひざ',(-pi,0.,0.,-.002,0.,0.)),(n+'足',())])
    ik[tip]=(n+'つま先',[(n+'足首',())])
def pack(fmt,*args):return st.pack('<'+fmt,*args)
def text(s):
    b=s.encode('utf-16-le');return pack('I',len(b))+b
def pair(s,t=''):return text(s)+text(t)
def create(label,scale):
    raw=bytearray(b'PMX '+pack('f9B',2.,8,0,0,4,4,4,4,4,4))
    raw+=pair(label,label)+pair('MMD 工坊 · 原创角色 Lumi','Lumi, an original character for MMD Atelier')
    raw+=pack('i',len(vertices))
    for v in vertices:
        raw+=pack('8f',*[o*scale for o in v[:3]],*v[3:8])
        raw+=pack('Bii2f',1,v[8],*v[9],1) if v[9] else pack('Bif',0,v[8],1)
    idx=np.array([i for f in faces for i in f],'<u4')
    raw+=pack('i',len(idx))+idx.tobytes()+pack('i',len(textures))+b''.join(text(t) for t in textures)
    raw+=pack('i',len(materials))
    for i,((name,en,color,tex,edge),ff) in enumerate(zip(materials,faces)):
        c=rgb(color)/255
        flags=(15 if i in (7,8,12,14,22) else 14)+(16 if edge else 0)
        raw+=pair(name,en)+pack('11fB5fiiBBB',*c,1,0,0,0,16,*(c*.396),flags,.252,.121,.194,1,edge,tex,-1,0,1,0)+text('')+pack('i',len(ff))
    raw+=pack('i',len(bones))
    for n,par,xyz in bones:
        flags=0x3e if n in ik else (0x1e if par<1 else 0x1a)
        raw+=pair(n)+pack('3fiiH3f',*[x*scale for x in xyz],par,int(n in ik),flags,0,.4,0)
        if n in ik:
            end,links=ik[n]
            raw+=pack('iifi',ids[end],24,.52,len(links))
            for name,limit in links:
                raw+=pack('iB',ids[name],bool(limit))
                if limit:raw+=pack('6f',*limit)
    raw+=pack('i',len(morphs))
    for name,en,panel in [('まばたき','blink',2),('あ','a',3),('笑い','laugh',2),('ウィンク','wink',2),('にこり','smile',3)]:
        delta=morphs[name]
        raw+=pair(name,en)+pack('BBi',panel,1,len(delta))
        for i,*xyz in delta:raw+=pack('I3f',i,*[x*scale for x in xyz])
    raw+=pack('i',3)+pair('Root','Root')+pack('BiBi',1,1,0,0)
    raw+=pair('表情','Expression')+pack('Bi',1,len(morphs))+b''.join(pack('Bi',1,i) for i in range(len(morphs)))
    raw+=pair('体','Body')+pack('Bi',0,len(bones)-1)+b''.join(pack('Bi',0,i) for i in range(1,len(bones)))
    raw+=pack('i',3)
    for k,shape,size,center,angle,mass,mode in [
        (head,0,(1.1,0,0),(0,13.55,.09),0,0,0),
        ('髪飾りA',2,(.35,1.66,0),(1.723,13.116,.51),.342,.44,2),
        ('髪飾りB',2,(.27,1.63,0),(2.074,10.99,.905),.0,.29,1)]:
        raw+=pair(k)+pack('iBHB14fB',ids[k],0,0xfffe,shape,*(np.array(size)*scale),*(np.array(center)*scale),
                           0,0,angle,mass,.64,.78,0,.45,mode)
    raw+=pack('i',2)
    for i,k in enumerate(['髪飾りA','髪飾りB']):
        raw+=pair(k)+pack('Bii24f',0,i,i+1,*(pos(k)*scale),0,0,0,*([0]*6),
                          -.32,-.22,-.23,.34,.23,.24,0,0,0,12,8,12)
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
    key('センター',offset=(z*.21,-.055*(1-w),0))
    key('上半身',-1.7-2.4*z,x=1,y=-4+6*z)
    key('頭',-3+5*z,x=2+2*z,y=6-9*z)
    key('左腕',-47+3*w,x=12,y=0)
    key('左ひじ',-5-3*w,x=11)
    key('左手首',5+7*z)
    key('右腕',-3+5*z,x=15,y=-5)
    key('右ひじ',-113+7*w,x=-7,y=-17)
    key('右手首',-12+17*w,x=2)
    key('右足',-2-1.45*z);key('左足',2-1.45*z)
    # A relaxed hand on the left and a gentle, looping wave on the right.
    key('左足ＩＫ',offset=(.182,0,.157))
    key('右足ＩＫ',offset=(-.138,0,-.084))
    for j,f in enumerate(['人指','中指','薬指','小指']):
        for m in (1,2,3):
            suffix=f+'１２３'[m-1]
            bend=(12+j*3)*(1+.15*z)*(.87 if m!=2 else 1.28)
            key('左'+suffix,x=bend*.52,y=bend*.85)
            key('右'+suffix,x=2-1.9*w,y=-3+1.25*z)
    key('左親指０',-14,x=4,y=9)
a=np.zeros(len(keys),vmdio.bone)
for j,(n,t,off,q) in enumerate(keys):
    a[j]['f0']=vmdio.fixed(n);a[j]['f1']=t;a[j]['f2']=off;a[j]['f3']=q
curve=[48]*4+[0]*4+[79]*4+[127]*4
a['f4']=sum([curve[j:]+[0]*j for j in range(4)],[])
motion.arr[0]=a
motion.arr[1]=np.array([(vmdio.fixed('まばたき'),t,v) for t,v in [(0,0),(35,0),(38,1),(40,0),(130,0),(133,1),(136,0),(240,0)]],vmdio.MORPH)
(P/'Step.vmd').write_bytes(motion.checked())
camera=vmdio.Vmd(name='@cam')
scenes=[
    (0,14.7,-.12,12.125,0,1,-4,0,30),(34,15.2,-.14,12.16,0,2,-1,0,30),(59,14.9,-.12,12.1,0,3,6,0,30),
    (60,11.72,0,12.98,0,1,13,2,29),(106,11.55,0,12.946,0,0,-4,0,29),(119,11.8,0,12.955,0,0,-4,0,29),
    (120,32.5,-.1,7.56,0,3,-17,-2,30),(163,33,-.15,7.67,0,2,2,0,30),(179,33,-.11,7.67,0,2,3,0,30),
    (180,19.3,-.22,10.91,0,1,20,0,30),(210,18.9,-.07,10.97,0,3,4,0,30),(240,14.7,-.12,12.125,0,1,-4,0,30)]
c=np.zeros(len(scenes),vmdio.cam)
for j,(t,d,x,y,z,r,s,b,a) in enumerate(scenes):
    c[j]['f0']=t;c[j]['f1']=-d*scale;c[j]['f2']=np.array([x,y,z])*scale;c[j]['f3']=np.radians([r,s,b])
vmdio.view(c)[:,32:56]=[38,89,12,115]*6
vmdio.set_angles(c,[r[-1] for r in scenes])
camera.arr[2]=c
(P/'Focus.vmd').write_bytes(camera.checked())
print(len(vertices),'vertices',sum(map(len,faces))//3,'triangles',len(bones),'bones')

