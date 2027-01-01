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
    img=mix(rgb('ffeadc'),rgb('fc967f'),.43*cheeks+.196*np.exp(-(u/.115)**2-((v-12.64)/.13)**2))
    img=mix(img,rgb('df94a1'),.37*np.exp(-((v-13.44)/.22)**2))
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
    iris=mix(iris,rgb('ffe697'),(np.sqrt(abs(a+.016))+np.sqrt(abs(b-.046)*.74)<.429))
    iris=mix(iris,rgb('ffeca6'),(abs(r-.73)<.04)&(b>.44)&(a>-.44))
    for px,py,size,c in [(-.46,-.49,.215,'fffef4'),(.5,.37,.099,'fffafa'),(-.13,-.59,.054,'ffdab4'),(-.59,.38,.077,'ffcf90'),(.01,.56,.07,'fff8df')]:
        iris=mix(iris,rgb(c),np.hypot(a-px,b-py)<size)
    img=np.where(((x<.5)&(y>.5))[...,None],iris,img)
    d=(x-.52)/.46;h=(y-.515)/.47
    hair=mix(rgb('394a73'),rgb('7ecece'),.269+.679*np.sin(h*pi))
    hair=mix(hair,rgb('31425e'),np.maximum(h-.61,0)*1.3+np.maximum(abs(d-.49)-.32,0)*1.65)
    hair=mix(hair,rgb('a8ede0'),np.clip((h-.767)*4,0,1)*.69)
    strand=.048*np.sin(d*54+3*h)+.035*np.sin(121*d-2*h)
    hair=mix(hair,rgb('21315b'),np.clip(abs(d-.5)*.27+strand,0,.19))
    k=h-.043*np.sin(d*4)-.04*np.sin(d*2)
    hair=mix(hair,rgb('ace3df'),((k>.27)&(k<.334+.017*np.cos(20*d))&((d<.63)|(d>.71)))*.66)
    hair=mix(hair,rgb('d6ffec'),((d>.236)&(d<.435)&(k>.285)&(k<.318))*.8)
    hair=mix(hair,rgb('3c526e'),(d>.84)*.44)
    hair=mix(hair,rgb('d5ffea'),((abs(d-.837+.051*np.cos(6*h))<.009)&(h>.37)&(h<.781))*.52)
    hair=mix(hair,rgb('274071'),(abs(d-.19+.06*np.sin(h*6))<.012)*.34)
    img=np.where(((x>.5)&(y>.5))[...,None],hair,img)
    Image.fromarray(np.uint8(img.clip(0,255))).save(P/textures[0])
    y,x=np.mgrid[0:256,0:256]/255.
    cloth=247+3*np.cos(2*pi*x*8)*np.sin(2*pi*y*8)+5*np.cos(4*pi*y)
    Image.fromarray(np.uint8(np.repeat(cloth[...,None],3,axis=2))).save(P/textures[1])
atlas()
# name, English, base sRGB, texture slot, edge scale
materials=[
 ('髪','Hair','ffffff',0,.68),('顔','Face','ffffff',0,0),
 ('白目','Sclera','fff9f4',-1,0),('瞳','Iris','ffffff',0,0),
 ('まつげ','Lashes','432439',-1,0),('肌','Skin','ffe0cd',-1,.47),
 ('ブラウス','Blouse','fff7e9',1,.55),('襟','Sailor collar','303954',-1,.55),
 ('リボン','Ribbon','b94558',-1,.48),('スカート','Pleats','37405c',1,.5),
 ('ソックス','Socks','423852',-1,.44),('靴','Boots','363042',-1,.6),
 ('金具','Brass','ffcd78',-1,.24),('ケープ','Cape','43618a',-1,.39),
 ('飾り','Sea glass','60d2c7',-1,.28),('口','Lip','ad4552',-1,0),
 ('髪飾り','Bow highlight','f37e77',-1,.23),('ライン','Piping','fff2de',-1,0),
 ('眉','Brows','684251',-1,0),('影','Ink','442b45',-1,0),
 ('袖口','Cuffs','496380',-1,.37),('髪筋','Loose hair','628ea1',-1,.46),
 ('裏地','Lining','793650',-1,.3),('頬','Blush','ea9587',-1,0)]
bones=[];ids={};vertices=[];faces=[[] for _ in materials]
expressions=[('まばたき','blink',2),('あ','a',3),('笑い','laugh',2),('ウィンク','wink',2),('にこり','smile',3),
             ('ウィンク右','wink R',2),('困る','concern',1),('怒り','stern',1),('上','brow up',1),('下','brow down',1),
             ('い','i',3),('う','u',3),('え','e',3),('お','o',3),('への字','frown',3)]
morphs={name:[] for name,_,_ in expressions}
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
    bone(n+'目',head,s*.35,12.981,-.244)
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


# Cross-sections in PMX units. Keep the jaw light and give the bridge, lips
# and chin independent depths, especially in profile.
face=np.array([
 (11.84,.032,.04,-.748),(11.882,.231,.246,-.59),(12.02,.546,.536,-.372),
 (12.194,.815,.781,-.192),(12.39,1.005,.95,-.061),(12.57,1.12,1.056,-.007),
 (12.798,1.186,1.099,.009),(13.07,1.213,1.119,.02),(13.4,1.242,1.151,.042),
 (13.774,1.253,1.165,.06),(14.12,1.197,1.123,.069),(14.43,1.047,.983,.076),
 (14.68,.793,.758,.075),(14.868,.442,.417,.075),(14.96,.012,.012,.075)])
face=path(face,4)
def section(y):
    return [np.interp(y,face[:,0],c) for c in face.T[1:]]
def bridge(x,y):
    return (.124*exp(-((y-12.635)/.125)**2-(x/.106)**2)
             +.041*exp(-((y-12.85)/.255)**2-(x/.132)**2)
             +.038*exp(-((y-12.32)/.081)**2-(x/.24)**2))
def fz(x,y):
    w,d,z=section(y)
    return z-d*sqrt(max(.001,1-(x/w)**2))-bridge(x,y)
def fno(u,v,p):return norm(np.array([.24*p[0],.07*(p[1]-13),-1.]))
def fp(x,y,d):return (x,y,fz(x,y)-d)
# Eye rotations use the shared centre of the sclera and the painted cornea.
ec=.35;ez=-.244;er=.826;cy=12.981
def globe(x,y,r=er):
    return ez-sqrt(max(.001,r*r-(abs(x)-ec)**2-(y-cy)**2))
def rim(x,y):
    # Follow the sphere near the aperture, blending back to the cheek.
    t=max(0,min(1,(abs(x)-.045)/.125,(1.064-abs(x))/.12,
                (.428-abs(y-cy))/.128))
    return fz(x,y)*(1-t)+(globe(x,y)-.036)*t
def lid(u):
    a=max(0,1-u*u)
    return cy+.048*u-.163*a**.635,cy+.048*u+.203*a**.54
def closure(u,smile):
    return cy+.048*u+(.036-.116*u*u if smile else -.105+.105*u*u)
def expression(index,target,label):
    delta=np.asarray(target)-vertices[index][:3]
    if delta@delta>1e-14:morphs[label].append((index,*delta))
for n,s in sides:
    wink='ウィンク' if s==1 else 'ウィンク右'
    cx=s*.534
    # Horizontal sections meet everywhere except the almond aperture.
    # The first six rows of each lid slide over the eye during a blink.
    xx=np.r_[np.linspace(0,.14,7)[:-1],np.linspace(.14,.928,35),np.linspace(.928,1.083,8)[1:]]
    angles=np.r_[np.arcsin(xx/1.209),np.linspace(math.asin(1.083/1.209),pi,42)[1:]]
    for upper in (False,True):
        grid=[];targets=[[],[]]
        for j in range(29):
            v=j/28;row=[]
            for i,a in enumerate(angles):
                u=max(-1,min(1,(1.209*sin(a)-.534)/.394)) if a<pi/2 else 1.
                low,high=lid(u)
                base=high if upper else low
                def point(h):
                    y=h+( (14.96 if upper else 11.84)-h)*v
                    w,d,z=section(y)
                    x=s*sin(a)*(w+(1.209-w)*max(0,1-abs(y-cy)/.428)*max(0,min(1,(1.24-a)/.18)))
                    if a>1.24 or abs(y-cy)>.43:
                        x=s*w*sin(a)
                        return x,y,z-d*cos(a)-(bridge(x,y) if a<1.24 else 0)
                    return x,y,rim(x,y)
                row.append(point(base))
                for l,target in enumerate(targets):
                    target.append(point(base+(closure(u,l)-base)*max(0,1-v*3.4)))
            grid.append(row)
        def face_normal(u,v,p):
            x,y,z=p
            no=np.array([x,(y-13.345)*.76,z-.08])
            flat=max(0,min(1,(-z-.1)*2.9))
            return norm(no*(1-flat)+flat*np.array([.276*x,.11*(y-13),-1]))
        part=patch(head,1,grid,back=(s<0)==upper,normal=face_normal,
                   uv=lambda u,v,p:(.5+s*angles[round(u*(len(angles)-1))]/T,.01+.46*(14.96-p[1])/3.16))
        for i,b,c in zip(part,*targets):
            expression(i,b,'まばたき');expression(i,b,wink);expression(i,c,'笑い')
    oval(head,5,(s*1.167,12.78,.008),(.175,.289,.157))
    oval(head,23,(s*1.23,12.78,-.121),(.088,.186,.056),12,7)
    oval(head,12,(s*1.248,12.51,-.091),(.064,.064,.066),10,6)
    oval(head,12,(s*1.382,12.311,-.311),(.037,.049,.039),10,5)
    line(head,12,[(s*1.25,12.486,-.091),(s*1.383,12.295,-.312),(s*1.477,11.919,-.451)],.012)
    star(head,14,s*1.478,11.908,-.463,.152,.12*s)
    white=[]
    for y in np.linspace(cy-.236,cy+.266,17):
        white.append([(x,y,globe(x,y)) for x in s*np.linspace(.102,.966,41)])
    patch(head,2,white,normal=fno,back=s<0)
    iris=[]
    for v in np.linspace(-1,1,25):
        row=[]
        for u in np.linspace(-1,1,33):
            x=cx+.203*u;y=cy+.025+.235*v*sqrt(max(0,1-u*u))
            row.append((x,y,globe(x,y,er+.009)))
        iris.append(row)
    patch(n+'目',3,iris,uv=lambda u,v,p:(.25+.226*(p[0]-cx)/.203,.747-.225*(p[1]-cy-.025)/.235),normal=fno)
    # Variable-width strokes on the rim. The tips move with the outer corner.
    def liner(upper,start,end,width,extra=lambda t:0,mat=4,depth=.024):
        rows=[];shapes=[[],[]]
        for v in (-.18,.42,1):
            row=[]
            for t in np.linspace(0,1,39):
                a=start+(end-start)*t;u=max(-1,min(1,a));x=s*(.534+.394*a)
                def pt(y):
                    y+=extra(t)+width(t)*v*(1 if upper else -1)
                    return x,y,rim(x,y)-depth
                row.append(pt(lid(u)[upper]))
                for l,target in enumerate(shapes):target.append(pt(closure(u,l)))
            rows.append(row)
        part=patch(head,mat,rows,normal=fno,back=(s<0)==upper)
        for i,b,c in zip(part,*shapes):
            expression(i,b,'まばたき');expression(i,b,wink);expression(i,c,'笑い')
    liner(True,-1,1,lambda t:.005+.057*sin(pi*.79*t)**.73+.034*t,depth=.037)
    liner(True,.75,1.235,lambda t:.09*(1-t)**.66,lambda t:.121*t*t,depth=.041)
    liner(True,.87,1.194,lambda t:.059*(1-t),lambda t:.032*t-.016,depth=.039)
    liner(False,-.18,1,lambda t:.003+.019*t,depth=.022)
    liner(False,-.81,-.55,lambda t:.008*sin(t*pi),mat=23)
    liner(True,-.71,.59,lambda t:.012*sin(t*pi),lambda t:.106-.018*t,mat=23,depth=.012)
    def stroke(m,coords,depth=.018):
        p=path(coords,4)
        return patch(head,m,[[(s*x,y+v*w,rim(x,y+v*w)-depth) for x,y,w in p] for v in [-.5,.5]],normal=fno,back=s<0)
    brow=stroke(18,[(.229,13.388,.007),(.426,13.459,.046),(.691,13.484,.036),(.862,13.446,.003)])
    for i in brow:
        x,y,z=vertices[i][:3]
        for label,t in [('困る',.09-.177*abs(x)),('怒り',-.154+.213*abs(x)),('上',.073),('下',-.066)]:
            expression(i,(x,y+t,rim(x,y+t)-.018),label)
    for j in range(3):
        x=.619+j*.067
        stroke(23,[(x,12.584+j*.011,.001),(x+.038,12.634+j*.011,.012),(x+.052,12.652+j*.011,.001)],.009)
# Delicate lower nose accent, attached to the bridge.
patch(head,23,[[fp(x,y+d,.006) for x,y in [(-.032,12.594),(.004,12.573),(.042,12.603)]] for d in [0,.012]],normal=fno)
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
        for label,d,dx in [('あ',v*6-.051*(1-u*u),-.19*x),('にこり',.043*u*u,.16*x),
                            ('い',v*1.3,.22*x),('う',v*2.8-.052*u*u,-.56*x),('え',v*4-.013,.19*x),
                            ('お',v*5.6-.05,-.39*x),('への字',-.104*u*u,-.087*x)]:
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
    return tube(k,m,controls,seg,6,uv=huv,**kw)
# Radial, tapered locks. Keeping the cross-section tangent to the skull
# prevents the broad, flat stripe across the nape of the former bob.
def lock(k,anchors,phase,mat=0,weight=None,sub=5):
    # centre, half-width, thickness, outward angle, twist
    rows=[];controls=path(anchors,sub)
    for j,(x,y,z,w,h,a,turn) in enumerate(controls):
        tangent=norm(controls[min(len(controls)-1,j+1),:3]-controls[max(0,j-1),:3])
        front=np.array([sin(a),0,cos(a)])
        side=norm(np.cross(tangent,front));up=np.cross(side,tangent)
        radial=up*cos(turn)+side*sin(turn)
        lateral=side*cos(turn)-up*sin(turn)
        rows.append([np.array([x,y,z])+lateral*cos(t)*max(.001,w)+radial*sin(t)*max(.001,h)
                     for t in np.linspace(-pi,pi,13)])
    def atlas_uv(u,v,p):
        return .522+.453*(.5-.486*cos(u*T)),.518+.45*max(0,min(1,v+.044*sin(phase)*sin(pi*v)))
    return patch(k,mat,rows,wrap=True,uv=atlas_uv,weight=weight)
for i in range(-6,7):
    a=i*.231-.036
    def radial(r,y,w,h,da,twist):
        t=a+da
        return (r*sin(t),y,.113+r*cos(t),w,h,t,twist)
    phase=i*2.07;d=sin(phase);b=cos(phase)
    lock(head,[radial(.175,15.154,.09,.088,-.31,.04),
               radial(.922,14.76,.229,.151,-.17,.09),
               radial(1.219,14.057,.271,.243,-.07,.05*d),
               radial(1.267,13.23,.264,.236,0,.25*d),
               radial(1.19,12.366,.229,.212,.076,.204*b),
               radial(1.042,11.954+.149*b,.171,.15,.066+.06*d,.31*d),
               radial(1.306+.121*b,11.65+.124*d,.061,.069,.02+.09*d,.1*b),
               radial(1.502+.105*d,11.609+.186*d,.002,.002,.092*d,0)],phase)
    if i%2==0:
        lock(head,[radial(1.15,14.653,.053,.054,-.08,0),
                   radial(1.487,13.681,.082,.058,.08,.1),
                   radial(1.48,12.879,.049,.031,.18,.3),
                   radial(1.4,12.311,.035,.015,.168,.4),
                   radial(1.587,11.811+.178*d,.002,.002,.046,0)],phase+.3)
for s in (-1,1):
    def sweep(ctrl,m=0):hair([(s*x,y,z,w,d) for x,y,z,w,d in ctrl],m)
    sweep([(.14,15.111,-.17,.12,.06),(.798,14.721,-.656,.347,.171),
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
      (.033,13.264,-1.264,.003,.004)])
hair([(-.113,15.101,-.302,.069,.071),(-.129,14.591,-1.119,.135,.121),
      (.072,14.01,-1.402,.117,.051),(.168,13.78,-1.362,.066,.046),
      (.101,13.427,-1.294,.003,.003)])
# Fine flyaways and barrettes.
hair([(-.445,14.335,-1.347,.024,.024),(-.47,13.826,-1.298,.045,.021),
      (-.693,13.5,-1.17,.008,.004),(-.787,13.395,-1.112,.002,.001)],21)
hair([(-.217,15.089,-.05,.042,.046),(-.303,15.483,-.132,.051,.032),
      (-.686,15.588,-.168,.037,.026),(-.967,15.356,-.155,.002,.002)])
for j in [0,1]:
    line(head,12,[(-1.303,13.844+j*.145,-.872),(-1.081,13.919+j*.145,-1.108),(-.909,13.982+j*.145,-1.211)],.034,8)
star(head,12,-.91,14.046,-1.226,.169,.3)
star(head,17,-1.294,13.908,-.957,.081,.1)
for s in (-1,1):
    for j in (0,1):
        hair([(s*1.128,14.123,-.836,.033,.025),
              (s*(1.438+.067*j),13.317,-.569,.072,.046),
              (s*(1.453+.128*j),12.513,-.616,.053,.043),
              (s*(1.676+.107*j),12.146-.281*j,-.637,.015,.012),
              (s*(1.695+.182*j),11.885-.188*j,-.634,.001,.001)])
    hair([(s*.702,14.228,-1.158,.038,.03),(s*.881,13.796,-1.164,.055,.032),
          (s*1.029,13.593,-1.032,.036,.021),(s*.996,13.343,-1.035,.001,.001)])
    hair([(s*1.112,13.538,-.956,.028,.022),(s*1.064,12.946,-.943,.053,.044),
          (s*.928,12.414,-.886,.042,.032),(s*1.031,12.179,-.836,.002,.002)])
# Simulated tail, with lower strands sharing the joint across the bend.
bone('髪飾りA',head,1.315,14.196,.408)
bone('髪飾りB','髪飾りA',2.083,12.042,.618)
def pony_weight(v):
    return ids['髪飾りB'],max(0,min(1,(.57-v)*7.5))
# A pair of S-curves separated at the tip. Flyaways share the exact same
# weight function so they do not detach when the chain swings.
for i in range(9):
    a=i*T/9;d=cos(a);w=sin(a);fine=i in (2,6,8)
    width=.39 if not fine else .128
    def curl(x,y,z,r,wid,thick,twist):
        t=a+twist
        return (x+r*sin(t),y,z+r*cos(t),width*wid,width*thick,t,.25*d+.6*twist)
    q=.195 if fine else 0
    lock('髪飾りA',[
        curl(1.224,14.28,.39,.06,.39,.38,-.68),
        curl(1.931,14.14,.46,.227,.732,.71,-.26),
        curl(2.316,13.39,.554,.391+q,.96,.84,-.15),
        curl(2.296,12.674,.561,.44+q,.92,.83,0),
        curl(2.072,12.022,.598,.352+q,.85,.69,.395),
        curl(1.995,11.195+.106*w,.809,.338+q,.747,.57,.714),
        curl(2.314,10.539+.29*w,1.075,.399+q,.595,.37,1.24),
        curl(2.848+.16*d,10.275+.36*w,1.123,.409+q,.31,.154,1.6),
        curl(2.915+.52*d,9.884+.496*w,1.114,.358,.004,.005,2.182)
    ],a,weight=pony_weight)
# Satellite arcs crossing the outer contour.
for j in range(2):
    hair([(1.373,14.308,.11,.029,.018),(2.388,14.196+.113*j,.244,.062,.026),
          (3.043+.092*j,13.232,.316,.033,.023),(2.98,12.626+.35*j,.4,.003,.003)],21,'髪飾りA')
def bow(k,m,c,f=1,angle=0,back=1):
    # Folded fabric with a contrasting lining and a faceted jewel setting.
    def xyz(x,y,z):
        return c+f*np.array([x*cos(angle)-y*sin(angle),x*sin(angle)+y*cos(angle),z*back])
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
    tube(waist,20,[(s*.6,8.335,-.529,.018),(s*.653,8.987,-.551,.019),(s*.761,9.584,-.632,.016)],6,
         weight=blend(top,.054,.928))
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
line(hip,12,[(.085,8.056,-.837),(.54,7.687,-1.016),(.924,7.566,-.964),(1.111,8.006,-.436)],.018)
star(hip,12,.922,7.529,-.969,.151,.26)
# Navigation mantle. Each panel has its own turn of cloth, gold tape
# and underside. The back carries a compass rose; no billboards.
def compass(k,c,r,s=1):
    x,y,z=c
    for v in (0,1):
        arc=[(x+r*(.74+.14*v)*sin(a),y+r*(.74+.14*v)*cos(a),z) for a in np.linspace(0,T,37)]
        line(k,12,arc,.012,5,1)
    star(k,12,x,y,z-s*.013,r,.0)
    star(k,17,x,y,z-s*.035,r*.59,.785)
    oval(k,14,(x,y,z-s*.064),(.17*r,.17*r,.079*r),12,6)
# Crossover epaulettes and a striped standing collar at the back
loft('首',7,[(11.324,.452,.429,0,.007),(11.51,.381,.368,0,.014),(11.58,.394,.375,0,.014)])
loft('首',12,[(11.524,.391,.376,0,.014),(11.55,.399,.38,0,.014)])
for s in [-1,1]:
    def mantle(u,v,bias=0):
        # v=0 neck, v=1 lower hem
        return (s*(.42+.809*v)*u,
                11.374-v*(1.608-.492*u**1.3+.05*sin(pi*u)),
                .398+.597*v-.206*u*u+.152*sin(pi*v)-.051*exp(-((v-.198)/.081)**2)+bias)
    for mat,bot,t in [(13,0,1),(12,.935,.957),(17,.877,.89)]:
        patch(top,mat,[[mantle(u,v,0 if mat==13 else .025) for u in np.linspace(0,1,17)]
                      for v in np.linspace(bot,t,9 if mat==13 else 2)],back=s<0)
    for m in [0,1]:
        line(top,12 if m==0 else 17,[(s*.046,10.831+m*.085,-.777),(s*.125,10.85+m*.085,-.779),
                  (s*.273,10.895+m*.085,-.741)],.015,5,2)
    star(top,12,s*1.086,10.797,-.661,.082,.24*s)
    # Piped waist darts and decorative fasteners
    for x,y,z in [(.614,8.718,-.555),(.699,9.147,-.594),(.762,9.557,-.65)]:
        oval(waist if y<9 else top,12,(s*x,y,z),(.041,.046,.032),9,5)
compass(top,(0,10.50,.955),.354,-1)
# A ribbon rosette, a falling chain and the sextant on the hair bow.
for j in range(2):
    line(head,12,[(1.406,14.314,-.938),(1.248-.062*j,14.045-.056*j,-.998),
                  (1.247-.09*j,13.849-.091*j,-.959),(1.401,13.721,-.87)],.011,6)
star(head,12,1.404,13.679,-.887,.119,.069)
star(head,17,1.404,13.679,-.923,.068,.069)
star(head,17,1.439,14.457,-1.139,.071,.24)
# Two narrow overlapping panels widen towards the back of the waist.
def sail(u,v,s,bias):
    a=.27+.61*v+(pi-.27-.61*v)*u
    fall=1.259+1.406*(sin(pi*u*.72)**.76)+.246*cos(3*pi*u)
    y=8.056-v*fall
    p=max(0,8.056-y);r=1+.021*cos(12*a+v)*v+bias
    return (s*(1.223+.545*p-.044*p*p)*sin(a)*r,y,-(.851+.469*p-.024*p*p)*cos(a)*r)
for s in (-1,1):
    for mat,lo,hi,bias in [(13,0,1,0),(12,.963,.982,.012),(14,.905,.921,.012)]:
        patch(hip,mat,[[sail(u,v,s,bias) for u in np.linspace(0,1,65)]
                  for v in np.linspace(lo,hi,17 if mat==13 else 2)],back=s==1)
    line(hip,12,[sail(0,v,s,.006) for v in np.linspace(.046,1,13)],.018,6,2)
    for j in range(4):
        x,y,z=sail(.008+.088*j,.776,s,.026)
        star(hip,12 if j%2==0 else 17,x,y,z,.091/(1+j*.22),.14*s)
# Pleated ivory petticoat and ruby turnback below the dark skirt.
def ruffle(a,k):
    return (sin(a)*(1.999+(.083-.05*k)*cos(28*a)-.191*k),
            5.098+.336*k+.047*cos(28*a+.3),
            -cos(a)*(1.612+(.062-.038*k)*cos(28*a)-.158*k))
for m,v0,v1 in [(6,0,1),(8,.13,.214)]:
    patch(hip,m,[[np.array(ruffle(a,k))*([1,1,1] if m==6 else [1.006,1,1.006])
                  for a in np.linspace(-pi,pi,225)] for k in [v0,v1]],wrap=True)
for j in range(-2,3):
    a=j*pi/8
    r=1.013+.055*cos(16*a)
    star(hip,12 if j%2 else 17,1.916*r*sin(a),6.011,-1.508*r*cos(a),.063+.036*(j%2==0))
# Hanging ribbon pair behind the bustle
bow(hip,8,np.array([0,8.002,.818]),.813,.043,-1)
for s in (-1,1):
    tube(hip,8,[(s*.043,8.016,.92,.131,.061),(s*.438,7.339,1.225,.155,.056),
                (s*.57,6.709,1.477,.162,.055),(s*.764,6.38+.181*s,1.636,.129,.043)])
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
    # Turned, scalloped edge on each sleeve, with a cloth lining.
    along=norm(W-E);lateral=norm(np.cross(along,[0,0,1]));up=norm(np.cross(along,lateral))
    def frill(t,v):
        r=.198+.077*v+.03*v*cos(11*t)
        return W+along*(.011+(.091+.017*cos(11*t))*v)+r*(lateral*cos(t)+up*sin(t))
    patch(e,17,[[frill(t,v) for t in np.linspace(-pi,pi,67)] for v in (0,.64,1)],back=True,wrap=True)
    shell(e,8,E,W,[(.883,.347),(.916,.34)])
    shell(a,20,A,E,[(.139,.475),(.21,.454)])
    oval(a,12,A+.38*(E-A)/2.08+[0,0,-.484],(.089,.087,.048),12,6)
    star(a,17,*(A+.38*(E-A)/2.08+[0,0,-.534]),.073)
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
    loft(ankle,7,[(1.612,.391,.398,x,-.048),(1.732,.343,.361,x,-.031)],24)
    loft(ankle,12,[(.209,.441,.927,x,-.467),(.26,.44,.917,x,-.465)],24)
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
        flags=(15 if i in (7,8,12,13,14,17,22) else 14)+(16 if edge else 0)
        # The facial paint supplies its own upper-lid shade. Keep the face
        # casting shadows on the collar without dark bands across the eyes.
        if i in (1,2,3,4,15,18,19,23):flags=6 if i==1 else 0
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
    for name,en,panel in expressions:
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
# Remove collapsed fans on the axes of small ornaments and iris tips.
xyz=np.array([v[:3] for v in vertices])
assert np.all(np.isfinite(xyz))
for idx,f in enumerate(faces):
    triangles=np.asarray(f).reshape(-1,3)
    a,b,c=xyz[triangles].transpose(1,0,2)
    area=np.linalg.norm(np.cross(b-a,c-a),axis=1)
    faces[idx]=triangles[area>1e-10].ravel().tolist()
    assert faces[idx], materials[idx][0]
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

