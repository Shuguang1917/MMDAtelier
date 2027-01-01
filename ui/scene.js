import * as T from './vendor/three.js';
import {CCDIKSolver} from './vendor/CCDIKSolver.js';
import {cache,clamp,call,S} from './common.js';
import {actorReady} from './monet.js';
import {JointView} from './wire.js';
import {FrameBudget,profile,profileName} from './performance.js';
import {Sun,lighting,outlineMaterial,SelfShadow,setShadowFlags} from './mmd.js';

const v3=(x=0,y=0,z=0)=>new T.Vector3(x,y,z);
const unitQ=new T.Quaternion(),tmpQ=new T.Quaternion(),tmpV=v3();
async function read(name,json=false){
    if(!name)return null;
    const r=await fetch(cache(name),{cache:'no-store'});
    if(!r.ok)throw new Error('预览文件读取失败，尝试刷新预览');
    return json?await r.json():new Float32Array(await r.arrayBuffer());
}
function cubic(t,p,q){return 3*t*(1-t)*((1-t)*p+t*q)+t*t*t}
function ease(t,x,y,z,w){
    if(t<.00001||t>.99999||x===y&&z===w)return t;
    let lo=0,hi=1,f=0;
    for(let i=0;i<13;i++){f=(lo+hi)*.5;if(cubic(f,x,z)<t)lo=f;else hi=f}
    return cubic(f,y,w);
}
function at(a,t,stride,lo=0,hi=a.length/stride){
    const last=hi-1,first=lo;
    while(lo<hi){const m=(lo+hi)>>>1;if(a[m*stride]<=t)lo=m+1;else hi=m}
    const i=Math.max(first,lo-1)*stride,j=Math.min(last,lo)*stride;
    return [i,j,i===j?0:clamp((t-a[i])/(a[j]-a[i]),0,1)];
}
function scalar(a,t,def=0,interpolate=false){
    if(!a?.length||a[0][0]>t)return def;
    let lo=0,hi=a.length;
    while(lo<hi){const m=(lo+hi)>>>1;if(a[m][0]<=t)lo=m+1;else hi=m}
    const l=a[lo-1],r=a[lo];
    return !interpolate||!r?l[1]:l[1]+(r[1]-l[1])*(t-l[0])/(r[0]-l[0]);
}
function cameraAt(a,t){
    const [i,j,u]=at(a,t,34);
    function mix(id,n){
        const p=j+10+n*4;
        const k=ease(u,a[p],a[p+2],a[p+1],a[p+3]);
        return a[i+id]+k*(a[j+id]-a[i+id]);
    }
    return {distance:mix(1,4),center:v3(mix(2,0),mix(3,1),-mix(4,2)),
        euler:new T.Euler(mix(5,3),mix(6,3),-mix(7,3),'YXZ'),
        fov:clamp(mix(8,5),1,175),ortho:!!a[i+9]};
}
function pose(a,n,m,t,b){
    const [i,j,u]=at(a,t,24,n,m);
    const factor=k=>ease(u,a[j+8+k],a[j+12+k],a[j+16+k],a[j+20+k]);
    const mix=k=>a[i+1+k]+(a[j+1+k]-a[i+1+k])*factor(k);
    b.position.add(tmpV.set(mix(0),mix(1),mix(2)));
    b.quaternion.fromArray(a,i+4).normalize().slerp(tmpQ.fromArray(a,j+4).normalize(),factor(3)).normalize();
}
async function motion(name,scene){
    if(!name)return null;
    const meta=await read(name,true),a=await read(meta.file);
    let start=0;
    const tracks=[];
    for(const [key,n,id] of meta.tracks){
        const bone=Number.isInteger(id)?scene.bones[id]:scene.lookup.get(key);
        if(bone)tracks.push({bone,start,end:start+n});
        start+=n;
    }
    return {a,tracks,morph:meta.morph,show:meta.show,ik:new Map(meta.ik)};
}
function shadePlane(){
    const cv=document.createElement('canvas');cv.width=cv.height=256;
    const g=cv.getContext('2d'),r=g.createRadialGradient(128,128,0,128,128,128);
    r.addColorStop(0,'#30235277');r.addColorStop(.35,'#34275e44');r.addColorStop(1,'#403b7300');
    g.fillStyle=r;g.fillRect(0,0,256,256);
    const tex=new T.CanvasTexture(cv);
    tex.colorSpace=T.SRGBColorSpace;
    const plane=new T.Mesh(new T.PlaneGeometry(1,1),new T.MeshBasicMaterial({map:tex,transparent:true,opacity:.87,depthWrite:false,side:T.DoubleSide}));
    plane.rotation.x=-Math.PI/2;plane.renderOrder=-1;
    return plane;
}
function createTex(name,lite){
    return new Promise(resolve=>{
        new T.TextureLoader().setCrossOrigin('anonymous').load(cache(name),t=>{
            t.flipY=false;t.colorSpace=T.SRGBColorSpace;t.wrapS=t.wrapT=T.RepeatWrapping;t.anisotropy=lite?1:4;
            try{
                const c=document.createElement('canvas');c.width=c.height=64;
                const ctx=c.getContext('2d',{willReadFrequently:true});ctx.drawImage(t.image,0,0,64,64);
                const data=ctx.getImageData(0,0,64,64).data;
                let full=0,half=0;
                for(let i=3;i<data.length;i+=4){if(data[i]<249)full++;if(data[i]>20&&data[i]<229)half++}
                t.userData.samples=data;t.userData.alpha=full>0;t.userData.blend=half>1000;
            }catch{}
            resolve(t);
        },undefined,()=>resolve(null));
    });
}
class Actor{
    constructor(data,raw,offsets){
        this.data=data;this.raw=raw;this.sun=new Sun();this.shadowRevision=0;
        const geo=this.geo=new T.BufferGeometry();
        let height=Number(data.head)*1.18||16;
        if(!data.wire){
        const attrs=new T.InterleavedBuffer(raw.subarray(0,data.nv*16),16);
        for(const [name,size,start] of [['normal',3,3],['uv',2,6],['skinIndex',4,8],['skinWeight',4,12]]){
            geo.setAttribute(name,new T.InterleavedBufferAttribute(attrs,size,start));
        }
        const pos=new Float32Array(data.nv*3);
        for(let i=0;i<data.nv;i++)for(let j=0;j<3;j++)pos[i*3+j]=raw[i*16+j];
        geo.setAttribute('position',new T.BufferAttribute(pos,3).setUsage(T.DynamicDrawUsage));
        geo.setIndex(new T.BufferAttribute(new Uint32Array(raw.buffer,data.nv*64,data.indices),1));
        const edgeAt=data.nv*16+data.indices;
        if(raw.length>=edgeAt+data.nv)geo.setAttribute('pmEdge',new T.BufferAttribute(raw.subarray(edgeAt,edgeAt+data.nv),1));
        geo.computeBoundingBox();
        height=geo.boundingBox.max.y-geo.boundingBox.min.y;
        }
        this.height=data.head>0&&height>2.5*data.head?data.head*1.2:height||16;
        let first=0;
        this.materials=data.mats.map((m,i)=>{
            geo.addGroup(first,m.n,i);first+=m.n;
            const color=new T.Color().setRGB(...m.c.slice(0,3));
            const mat=new T.MeshPhongMaterial({color,opacity:clamp(m.c[3],0,1),side:m.f&1?T.DoubleSide:T.FrontSide,
                transparent:m.c[3]<.999,alphaTest:.04,shininess:data.lumi?36:12,specular:data.lumi?0x232238:0x101010});
            if(data.lumi)color.convertSRGBToLinear();
            mat.userData={sun:this.sun,base:color.clone(),original:mat.emissive.clone(),alpha:mat.opacity};
            return mat;
        });
        const mesh=this.object=new T.SkinnedMesh(geo,this.materials);
        mesh.frustumCulled=false;
        setShadowFlags(mesh,data.mats);
        this.bones=data.bones.map(([name,p,x,y,z])=>{
            const b=new T.Bone();b.name=name;b.position.set(x,y,-z);return b;
        });
        this.lookup=new Map();
        for(let i=0;i<this.bones.length;i++){
            const b=this.bones[i],p=data.bones[i][1],par=this.bones[p];
            if(par){
                const [,,x,y,z]=data.bones[p];b.position.sub(tmpV.set(x,y,-z));
                par.add(b);
            }else mesh.add(b);
            if(!this.lookup.has(b.name))this.lookup.set(b.name,b);
            b.userData.base=b.position.clone();
        }
        this.skeleton=new T.Skeleton(this.bones);
        mesh.bind(this.skeleton);
        const ok=id=>id>=0&&id<this.bones.length;
        this.grants=data.grants.filter(([id,src,ratio,flags])=>ok(id)&&ok(src)&&Math.abs(ratio)<10&&(flags&768)).sort((a,b)=>a[4]-b[4]);
        this.iks=data.ik.filter(([i,e,n,a,links])=>ok(i)&&ok(e)&&links.length<=24&&links.every(([id])=>ok(id))).slice(0,64).map(([target,effector,n,maxAngle,links])=>({
            target,effector,iteration:clamp(n,1,12),maxAngle,
            links:links.map(([index,limits])=>{
                const result={index};if(limits.length===6){
                    result.rotationMin=v3(-limits[3],-limits[4],limits[2]);result.rotationMax=v3(-limits[0],-limits[1],limits[5]);
                }
                return result;
            })
        }));
        if(this.iks.length)this.solver=new CCDIKSolver(mesh,this.iks);
        this.scheduleGrants();
        this.morph=new Map();this.groups=new Map(data.morph.groups);this.touched=new Set();
        let k=0;
        for(const [nm,n] of data.morph.entries){if(!this.morph.has(nm))this.morph.set(nm,offsets.subarray(k,k+4*n));k+=4*n}
        this.textures=new Map();this.mapped=false;this.pending=0;this.progress=0;
        this.lite=data.quality==='lite';
        this.wire=!!data.wire;this.poseFrame=-1;
    }
    scheduleGrants(){
        // Helper bones driven by IK (arm shells, sleeves) have no final rotation
        // until their solver runs. Schedule inheritance once, including chains.
        const ready=new Map();
        this.preGrants=[];
        this.iks.forEach((ik,k)=>{
            ik.grants=[];
            for(const {index} of ik.links)ready.set(index,k);
        });
        for(const g of this.grants){
            const [dst,src]=g,k=ready.get(src);
            if(k===undefined)this.preGrants.push(g);
            else{
                this.iks[k].grants.push(g);
                ready.set(dst,Math.max(k,ready.get(dst)??-1));
            }
        }
    }
    async maps(refresh){
        const d=this.data,names=new Map(),byName=new Map();
        for(const [i,m] of d.mats.entries()){
            for(const [file,tid,sphere] of [[m.tex,m.tid,false],[m.sphere,m.sid,true],[m.toon,m.toonId,2]]){
                if(!file)continue;
                if(!names.has(file)){names.set(file,{tex:file,tid,n:0});byName.set(file,[])}
                names.get(file).n+=m.n;
                byName.get(file).push([i,sphere]);
            }
        }
        // Prioritize large, visible surfaces. Only one small decode batch may be in flight.
        const jobs=[...names.values()].sort((a,b)=>b.n-a.n);
        this.pending=jobs.length;this.total=jobs.length;
        const attach=async(m,key)=>{
            const tex=key?await createTex(key,this.lite):null;
            if(this.dead){tex?.dispose();return}
            this.pending--;this.progress++;
            if(!tex){d.lost++;return}
            this.textures.set(m.tex,tex);
            for(const [i,sphere] of byName.get(m.tex)){
                const mat=this.materials[i];
                if(sphere){
                    mat.userData[sphere===2?'ramp':'sphere']=tex;
                    lighting(mat,d.mats[i],this.classic);continue
                }
                mat.map=tex;this.shadowRevision++;
                if(tex.userData.blend){mat.transparent=true;mat.depthWrite=false}
                mat.alphaTest=tex.userData.alpha ? .23 : .035;mat.needsUpdate=true;
            }
            document.dispatchEvent(new CustomEvent('mapready',{detail:{path:d.path,tid:m.tid,name:key}}));
        };
        try{
            while(jobs.length&&!this.dead){
                const part=jobs.splice(0,d.deferred?(this.lite?1:2):4);
                const made=d.deferred?await call('textureChunk',{path:d.path,sha:d.sha,ids:part.map(m=>m.tid),edge:d.edge}):null;
                if(this.dead)return;
                await Promise.all(part.map(m=>attach(m,made?made[m.tid]:m.tex)));
                if(!this.dead)refresh(false);
            }
        }catch(e){
            this.loadError=e.message;d.lost+=this.pending;
        }finally{
            this.mapped=true;this.pending=0;
            if(!this.dead)refresh(true);
        }
    }
    setLook(classic){
        if(this.classic===classic)return;
        this.classic=classic;
        this.materials.forEach((mat,i)=>lighting(mat,this.data.mats[i],classic));
        if(classic&&!this.lite&&!this.edges&&this.geo.getAttribute("pmEdge")){
            this.edges=this.data.mats.map(outlineMaterial);
            this.outline=new T.SkinnedMesh(this.geo,this.edges);
            this.outline.bind(this.skeleton,this.object.bindMatrix);
            this.outline.frustumCulled=false;this.outline.renderOrder=1;
            this.object.add(this.outline);
            this.edges.forEach((e,i)=>e.visible=e.userData.draw&&this.materials[i].visible);
        }
        if(this.outline)this.outline.visible=classic;
    }
    highlight(id,solo=false){
        for(const [i,mat] of this.materials.entries()){
            const visible=id==null||i===id||!solo;
            if(mat.visible!==visible)this.shadowRevision++;
            mat.visible=visible;
            if(this.edges)this.edges[i].visible=mat.visible&&this.edges[i].userData.draw;
            mat.emissive.copy(mat.userData.original);
            if(i===id&&!solo)mat.emissive.add(new T.Color(0x763fd0).multiplyScalar(.45));
        }
    }
    expressions(channels,t){
        const pos=this.geo.attributes.position;
        let lo=pos.count,hi=-1;
        if(this.touched.size){
            lo=this.exprLo??0;hi=this.exprHi??pos.count-1;
            for(const i of this.touched)pos.setXYZ(i,this.raw[i*16],this.raw[i*16+1],this.raw[i*16+2]);
            this.touched.clear();pos.needsUpdate=true;
        }
        this.exprLo=pos.count;this.exprHi=-1;
        const active=new Set(),weights=new Map();
        let remaining=20000;
        const apply=(nm,w,level=0)=>{
            if(!w||level>4||!Number.isFinite(w)||active.has(nm)||--remaining<0)return;
            if(this.groups.has(nm)){
                active.add(nm);
                for(const [sub,v] of this.groups.get(nm)){if(remaining<=0)break;apply(sub,v*w,level+1)}
                active.delete(nm);return;
            }
            if(this.morph.has(nm))weights.set(nm,(weights.get(nm)||0)+w);
        };
        for(const [key,arr] of channels)apply(key,scalar(arr,t,0,true));
        for(const [nm,w] of weights){
            const a=this.morph.get(nm);
            for(let j=0;j<a.length;j+=4){
                const i=a[j];if(i>=pos.count)continue;
                this.touched.add(i);this.exprLo=Math.min(this.exprLo,i);this.exprHi=Math.max(this.exprHi,i);
                for(let k=0;k<3;k++)pos.array[i*3+k]+=w*a[j+1+k];
            }
        }
        lo=Math.min(lo,this.exprLo);hi=Math.max(hi,this.exprHi);
        if(hi>=lo){
            if(!pos.updateRanges.length)pos.addUpdateRange(lo*3,(hi-lo+1)*3);
            else{
                const r=pos.updateRanges[0];
                const end=Math.max(r.start+r.count,(hi+1)*3);
                r.start=Math.min(r.start,lo*3);r.count=end-r.start;
            }
            pos.needsUpdate=true;
        }
    }
    grant([i,src,amount,flags]){
        const b=this.bones[i],source=this.bones[src];
        if(flags&256)b.quaternion.multiply(tmpQ.identity().slerp(source.quaternion,amount));
        if(flags&512)b.position.addScaledVector(tmpV.copy(source.position).sub(source.userData.base),amount);
        return b;
    }
    update(m,t){
        this.object.visible=!m||!!scalar(m.show,t,1);
        if(this.poseMotion===m&&(this.poseFrame===t||!m))return;
        this.poseMotion=m;this.poseFrame=t;this.shadowRevision++;
        // Untouched accessory and hair bones keep their local bind matrix.
        // Direct animation, grant and IK links are the only mutable joints.
        if(this.poseBindings!==m||!this.animated){
            const set=new Set(m?.tracks.map(ch=>ch.bone));
            for(const [i] of this.grants)set.add(this.bones[i]);
            for(const ik of this.iks)for(const link of ik.links)set.add(this.bones[link.index]);
            for(const b of this.bones){
                b.position.copy(b.userData.base);b.quaternion.identity();
                b.matrixAutoUpdate=set.has(b);b.updateMatrix();
            }
            this.animated=[...set];this.poseBindings=m;
        }else{
            for(const b of this.animated){b.position.copy(b.userData.base);b.quaternion.identity()}
        }
        if(m){
            for(const ch of m.tracks)pose(m.a,ch.start,ch.end,t,ch.bone);
            for(const grant of this.preGrants)this.grant(grant);
        }
        this.object.updateMatrixWorld(true);
        if(m&&this.solver)for(const ik of this.iks){
            if(scalar(m.ik.get(this.bones[ik.target].name),t,1))this.solver.updateOne(ik);
            for(const grant of ik.grants)this.grant(grant).updateMatrixWorld(true);
        }
        if(!this.wire&&(this.touched.size||m?.morph?.length))this.expressions(m?.morph||[],t);
    }
    dispose(){
        this.dead=true;this.poseMotion=this.poseBindings=null;
        this.edges?.forEach(e=>e.dispose());this.geo.dispose();this.skeleton.dispose();
        for(const mat of this.materials)mat.dispose();
        for(const t of this.textures.values())t.dispose();
    }
}
class Stage{
    constructor(){
        this.scene=new T.Scene();this.camera=new T.PerspectiveCamera(30,16/9,.04,10000);
        this.flat=new T.OrthographicCamera(-1,1,1,-1,.02,10000);
        this.scene.add(new T.HemisphereLight(0xfffaff,0xeae6ff,2.14));
        const light=(x,y,z,value,color)=>{
            const lamp=new T.DirectionalLight(color,value);lamp.position.set(x,y,z);this.scene.add(lamp)
        };
        light(4,7,6,1.83,0xfff7f2);light(-4,3,3,.64,0xebf1ff);light(-3,5,-6,1.65,0xe0d9ff);
        this.shadows=new SelfShadow(this.scene);this.plane=shadePlane();this.scene.add(this.plane);
        this.aspect=16/9;this.compare='after';this.split=.5;this.frame=0;this.revision=0;this.refTicket=0;
        this.reset();this.pixel=1.5;this.budget=new FrameBudget();
        this.observer=new ResizeObserver(()=>this.requestDraw());
        this.scene.updateMatrixWorld(true);
        this.scene.matrixWorldAutoUpdate=false;
        document.addEventListener('palettechange',()=>{if(this.wire)this.requestDraw()});
    }
    reset(){this.yaw=0;this.pitch=.085;this.dist=1;this.lift=0}
    releaseRenderer(){
        const old=this.renderer;
        this.revision++;
        this.clear();
        this.plane.material.map.dispose();this.plane.material.dispose();this.plane.geometry.dispose();
        this.renderer=null;this.width=0;
        old.dispose();old.forceContextLoss();
    }
    init(mode){
        if(mode==='skeleton'){
            if(!this.joints)this.joints=new JointView();
            return this.joints.canvas;
        }
        // Default-framebuffer multisampling is immutable after context creation.
        const lite=mode==='lite',msaa=!lite&&S.cfg.antialias!=='off';
        if(this.renderer&&this.requestedMSAA!==msaa)this.releaseRenderer();
        if(!this.renderer){
            try{
                const options={antialias:msaa,alpha:true,powerPreference:lite?'low-power':'default',preserveDrawingBuffer:false};
                let renderer;
                try{renderer=new T.WebGLRenderer(options)}
                catch(e){
                    if(!msaa)throw e;
                    renderer=new T.WebGLRenderer({...options,antialias:false});
                }
                this.renderer=renderer;this.requestedMSAA=msaa;
                const gl=renderer.getContext();
                this.samples=gl.getContextAttributes()?.antialias?gl.getParameter(gl.SAMPLES):0;
                this.renderer.autoClear=false;
                this.renderer.domElement.addEventListener('webglcontextlost',e=>{
                    if(renderer!==this.renderer)return;
                    e.preventDefault();S.noGL=true;
                    if(this.target&&!this.wire)S.refresh();
                });
                this.renderer.domElement.addEventListener('webglcontextrestored',()=>{
                    if(renderer!==this.renderer)return;
                    S.noGL=false;this.width=0;this.shadows.release();
                });
            }catch{
                S.noGL=true;
                throw new Error('WebGL 2 不可用，切换为骨架预览');
            }
        }
        return this.renderer.domElement;
    }
    mount(el,orbit=false,mode=profile()){
        clearTimeout(this.idle);
        const canvas=this.init(mode);
        this.orbit=orbit;this.wire=mode==='skeleton';this.quality=mode;
        if(this.canvas===canvas&&el===this.target&&canvas.parentNode===el)return;
        if(this.wire&&this.renderer){
            this.renderer.setDrawingBufferSize(1,1,1);this.width=0;
        }
        if(!this.wire&&this.joints){
            this.joints.canvas.width=1;this.joints.canvas.height=1;
        }
        this.canvas?.remove();this.canvas=canvas;this.canvas.className='model-view';
        this.target=el;this.observer.disconnect();this.observer.observe(el);el.prepend(canvas);
    }
    requestDraw(){
        if(!this.target||this.scheduled)return;
        this.scheduled=requestAnimationFrame(()=>{this.scheduled=0;this.draw()});
    }
    loading(a,done){
        if(a.dead)return;
        if(done&&a===this.actor)actorReady(a);
        if(!this.target)return;
        this.indicate();
        if(done||!this.playing&&performance.now()-(this.lastRefresh||0)>100){
            this.lastRefresh=performance.now();this.requestDraw();
        }
    }
    indicate(){
        const label=document.getElementById('preview-budget');
        if(!label||!this.actor)return;
        const a=this.actor,b=this.refActor;
        const todo=a.pending+(b?.pending||0),total=(a.total||0)+(b?.total||0);
        const lost=(a.mapped?a.data.lost:0)+(b?.mapped?b.data.lost:0);
        const text=[profileName(this.quality)];
        if(todo)text.push('贴图 '+(total-todo)+'/'+total);
        else if(lost)text.push(lost+' 张贴图缺失');
        const aa=[];
        if(!this.wire){
            if(this.samples>1)aa.push(this.samples+'× MSAA');
            if(this.superScale>1.01)aa.push(this.superScale.toFixed(1)+'× SSAA');
        }
        if(S.cfg.monitor){
            if(this.width>=700)text.push(...aa);
            if(this.playing&&this.budget.fps)text.push(this.budget.fps+' fps');
            else if(this.canvas)text.push(this.canvas.width+' × '+this.canvas.height);
        }
        const str=text.join(' · ');
        if(label.textContent!==str)label.textContent=str;
        label.title=S.noGL?'WebGL 2 不可用，已自动改用骨架':'预览性能设置 · '+(aa.join(' + ')||'模型抗锯齿未启用')+(a.loadError?' · '+a.loadError:'');
        label.classList.toggle('pending',todo>0);
        label.classList.toggle('missing',!!lost);
    }
    playback(on){
        if(!on&&!this.playing)return;
        this.playing=on;this.budget.reset();this.indicate();
        if(!on)this.requestDraw();
    }
    measure(t,rate){
        if(this.budget.sample(t,rate))this.indicate();
    }
    dropReference(){
        this.refTicket++;
        if(this.refActor){
            this.scene.remove(this.refActor.object);this.refActor.dispose();
            this.refActor=null;this.refMotion=null;this.refFile=null;
        }
        if(this.compare==='reference')this.compare='after';
    }
    async reference(file){
        if(this.refActor&&this.refFile===file)return this.refActor;
        this.dropReference();
        if(!this.actor||!this.target||!this.before)throw new Error('请先完整载入角色和镜头');
        const ticket=this.refTicket;
        const data=await read(file,true);
        const [raw,delta]=await Promise.all([read(data.file),read(data.morph.file)]);
        if(ticket!==this.refTicket)return null;
        const other=new Actor(data,raw,delta);
        try{
            const om=await motion(this.state.oldMotion,other);
            if(ticket!==this.refTicket){other.dispose();return null}
            this.refActor=other;this.refFile=file;this.refMotion=om;
            other.object.visible=false;
            this.scene.add(other.object);
            other.ready=other.maps(done=>this.loading(other,done));
            return other;
        }catch(e){other.dispose();throw e}
    }
    detach(){
        this.dropReference();
        this.observer?.disconnect();this.target=null;this.revision++;this.canvas?.remove();
        cancelAnimationFrame(this.scheduled);this.scheduled=0;
        clearTimeout(this.idle);
        this.idle=setTimeout(()=>{if(!this.target){
            this.clear();
            if(this.renderer){this.renderer.setDrawingBufferSize(1,1,1);this.width=0}
            if(this.joints){this.joints.canvas.width=1;this.joints.canvas.height=1}
            call('flush').catch(()=>{});
        }},this.quality==='lite'||this.wire?850:15000);
    }
    clear(){
        this.dropReference();
        if(this.actor){this.scene.remove(this.actor.object);this.actor.dispose()}
        this.actor=null;actorReady(null);this.model=null;this.state=null;this.current=null;this.after=this.before=this.oldMotion=this.motion=null;
        this.lightKeys=this.shadowKeys=null;
        this.shadows.release();this.renderer?.renderLists.dispose();
        if(this.renderer&&!S.noGL)this.renderer.clear();
        if(this.wire&&this.joints)this.joints.ctx.clearRect(0,0,this.joints.w,this.joints.h);
    }
    async load(state){
        const n=++this.revision,check=()=>n===this.revision;
        if(this.refActor&&this.state?.oldMotion!==state.oldMotion)this.dropReference();
        if(this.model!==state.model){
            this.clear();this.reset();
            const data=await read(state.model,true);
            const [raw,delta]=await Promise.all([read(data.file),read(data.morph.file)]);
            if(!check())return false;
            const actor=new Actor(data,raw,delta);
            this.actor=actor;this.model=state.model;this.scene.add(actor.object);
            this.plane.scale.set(actor.height*.77,actor.height*.5,1);
            actor.key=state.model;
            actor.ready=actor.maps(done=>this.loading(actor,done));
        }
        const a=this.actor,old=this.state;
        const m=state.motion&&old?.motion===state.motion&&this.motion?this.motion:motion(state.motion,a);
        const om=state.motion===state.oldMotion?m:state.oldMotion&&old?.oldMotion===state.oldMotion&&this.oldMotion?this.oldMotion:motion(state.oldMotion,a);
        const originalCam=old?.before===state.before&&this.before?this.before:read(state.before);
        const adjusted=state.after===state.before?originalCam:old?.after===state.after&&this.after?this.after:read(state.after);
        const light=old?.light===state.light?this.lightKeys:read(state.light);
        const shadow=old?.shadow===state.shadow?this.shadowKeys:read(state.shadow);
        const [before,after,original,current,lights,shadows]=await Promise.all([originalCam,adjusted,om,m,light,shadow]);
        if(!check())return false;
        this.lightKeys=lights;this.shadowKeys=shadows;
        this.before=before;this.after=after;this.motion=current;this.oldMotion=original;this.state=state;
        a.highlight(null);
        this.indicate();
        if(this.static)this.requestDraw();
        return check();
    }
    frameKeys(){
        const ar=this.before||this.after,keys=[];
        if(ar)for(let i=0;i<ar.length;i+=34)keys.push(ar[i]);
        return keys;
    }
    renderOne(original,w,h){
        const ref=!!(original&&this.compare==='reference'&&this.refActor);
        const a=ref?this.refActor:this.actor,t=this.frame;
        if(ref)this.actor.object.visible=false;
        else if(this.refActor)this.refActor.object.visible=false;
        this.plane.scale.set(a.height*.77,a.height*.5,1);
        const c=original?this.before:this.after;
        const p=!this.orbit&&c?.length?cameraAt(c,t):{
            distance:-a.height*2.25*this.dist,center:v3(0,a.height*(.49+this.lift),0),euler:new T.Euler(this.pitch,this.yaw,0,'YXZ'),fov:30};
        if(this.liveShift&&!original&&!this.orbit&&c?.length){
            p.distance*=this.liveShift.zoom;p.center.y+=this.liveShift.y;
        }
        const cam=p.ortho?this.flat:this.camera;
        cam.aspect=w/h;
        if(p.ortho){
            const half=Math.max(.01,Math.abs(p.distance))*Math.tan(p.fov*Math.PI/360);
            cam.left=-half*w/h;cam.right=-cam.left;cam.top=half;cam.bottom=-half;
        }else cam.fov=p.fov;
        cam.quaternion.setFromEuler(p.euler);
        cam.position.set(0,0,-p.distance).applyQuaternion(cam.quaternion).add(p.center);
        cam.updateProjectionMatrix();
        a.update(this.orbit&&this.static?null:ref?this.refMotion:original?this.oldMotion:this.motion,t);
        if(this.wire){
            cam.updateMatrixWorld(true);
            this.joints.render(a,cam,this.clipLeft||0,this.clipRight??w);
            this.lastCamera=cam;return p;
        }
        const classic=S.cfg.mmdLook!==false;
        if(classic)a.sun.sample(a,this.lightKeys,this.lightKeys?at(this.lightKeys,t,7):null);
        a.setLook(classic);
        const shadowOn=!this.shadowKeys||t<this.shadowKeys[0]||this.shadowKeys[at(this.shadowKeys,t,2)[0]+1]!==0;
        this.shadows.configure(this.renderer,a,this.quality,classic&&S.cfg.selfShadow!==false&&shadowOn);
        const root=a.lookup.get('センター');
        if(root){const xyz=tmpV.setFromMatrixPosition(root.matrixWorld);this.plane.position.set(xyz.x,.01,xyz.z)}
        else this.plane.position.set(0,.01,0);
        this.plane.visible=a.object.visible&&cam.position.y>0&&!this.noShadow;
        this.plane.updateMatrixWorld();this.renderer.render(this.scene,cam);this.lastCamera=cam;
        return p;
    }
    draw(){
        if(!this.target?.isConnected||!this.actor||this.wire!==this.actor.wire)return;
        const w=this.target.clientWidth,h=this.target.clientHeight,r=this.renderer;
        if(!w||!h)return;
        const divided=(this.compare==='split'||this.compare==='reference')&&!this.orbit;
        const x=Math.round(w*this.split),low=this.quality==='lite';
        const ceiling=this.wire?1.5:low?1:this.quality==='quality'?2:this.pixel||1.5;
        const pixels=low?1080000:this.quality==='quality'?6800000:3400000;
        const dynamic=this.playing&&S.cfg.adaptive&&this.quality!=='quality'&&!this.wire?this.budget.ratio:1;
        // Render above native resolution into the same alpha canvas. WebView2
        // downsamples it to the existing CSS box (including the split view).
        const aa=S.cfg.antialias,previousScale=this.superScale;
        const scale=this.wire||low||aa==='off'?1:aa==='super'?2:aa==='auto'&&this.samples<2?1.5:1;
        const px=Math.min(Math.min(ceiling,devicePixelRatio)*scale,4096/Math.max(w,h),Math.sqrt(pixels/(w*h)))*dynamic;
        this.superScale=px/devicePixelRatio;
        if(this.wire){
            this.joints.begin(w,h,px);
            this.clipLeft=0;this.clipRight=divided?x:w;
            if(divided){this.renderOne(true,w,h);this.clipLeft=x;this.clipRight=w}
            this.current=this.renderOne(this.compare==='before'&&!this.orbit,w,h);
        }else{
            if(!r)return;
            if(this.width!==w||this.height!==h||r.getPixelRatio()!==px){
                r.setDrawingBufferSize(w,h,px);this.width=w;this.height=h;
                r.setViewport(0,0,w,h);
            }
            r.setScissorTest(false);r.clear();
            if(divided){
                r.setScissorTest(true);r.setScissor(0,0,x,h);
                this.renderOne(true,w,h);
                r.setScissor(x,0,w-x,h);
            }
            this.current=this.renderOne(this.compare==='before'&&!this.orbit,w,h);
            if(divided)r.setScissorTest(false);
        }
        if(!this.playing&&(S.cfg.monitor||previousScale!==this.superScale))this.indicate();
    }
    drag(dx,dy){this.yaw-=dx*.011;this.pitch=clamp(this.pitch-dy*.01,-1.48,1.48);this.requestDraw()}
    wheel(dy,vertical){if(vertical)this.lift=clamp(this.lift+.0006*dy,-.6,.95);else this.dist=clamp(this.dist*Math.exp(.0011*dy),.075,4);this.requestDraw()}
    pick(e){
        if(!this.actor||!this.lastCamera)return -1;
        const rect=this.canvas.getBoundingClientRect(),ray=new T.Raycaster();
        ray.setFromCamera({x:2*(e.clientX-rect.x)/rect.width-1,y:1-2*(e.clientY-rect.y)/rect.height},this.lastCamera);
        return ray.intersectObject(this.actor.object,false)[0]?.face?.materialIndex??-1;
    }
}
export const stage=new Stage();
