// PMX lighting and outline passes for the MMD-style viewport.
// Custom ramps and sphere maps always come from the project. Shared ramps use
// analytic approximations to avoid needing files from an MMD installation.
import * as T from './vendor/three.js';
import {clamp} from './common.js';
const grey=154/255;

// Store direction and light RGB per actor. Every PMX group shares these
// uniforms, so scrubbing light keys does not recompile shader programs.
export class Sun{
    constructor(){
        this.dir=new T.Vector3(.5,1,.5).normalize();
        this.rgb=new T.Vector3(grey,grey,grey);
        this.tmp=new T.Vector3();
        this.animated=false;
    }
    tint(mat,m){
        const c=m.c,s=m.shade,v=this.rgb;
        mat.color.setRGB(clamp(c[0]*v.x+s[4],0,1),clamp(c[1]*v.y+s[5],0,1),clamp(c[2]*v.z+s[6],0,1)).convertSRGBToLinear();
    }
    sample(actor,a,indices){
        if(!a&&!this.animated)return;
        this.animated=!!a;
        const [i,j,u]=indices||[0,0,0];
        const mix=k=>a[i+k]+(a[j+k]-a[i+k])*u;
        // VMD stores the direction of incoming light. The viewport reflects Z.
        const v=this.tmp;
        if(a)v.set(-mix(4),-mix(5),mix(6));
        if(!a||v.lengthSq()<1e-10)v.set(.5,1,.5);
        v.normalize();
        if(!v.equals(this.dir)){this.dir.copy(v);actor.shadowRevision++}
        if(a)v.set(mix(1),mix(2),mix(3)).clampScalar(0,1);
        else v.setScalar(grey);
        if(!v.equals(this.rgb)){
            this.rgb.copy(v);
            if(actor.classic)actor.materials.forEach((mat,k)=>this.tint(mat,actor.data.mats[k]));
        }
    }
}
const ramps=[
    [0xffffff,0xcdcdcd,.50,.035],[0xffffff,0xf5e1e1,.50,.04],
    [0xffffff,0x9a9a9a,.50,.035],[0xffffff,0xf8efeb,.5,.045],
    [0xffffff,0xfee7de,.62,.065],[0xffed61,0xc3ac03,.65,.085]
];
const white=[0xffffff,0xffffff,.5,.04];

export function lighting(mat,m,classic){
    const {sphere,ramp,sun}=mat.userData,s=m.shade;
    mat.color.copy(mat.userData.base);
    if(classic)sun.tint(mat,m);
    const receives=!!(m.f&8);
    mat.customProgramCacheKey=()=>['atelier2',classic,receives,!!ramp,sphere?m.env:0].join('-');
    mat.onBeforeCompile=shader=>{
        let decl='',body='';
        if(classic){
            // Three supplies the skinned depth pass and the filtered visibility.
            // Shadows select the dark end of the PMX ramp, keeping colored
            // shadows and avoiding a second darkening of an already unlit face.
            if(receives)shader.fragmentShader=shader.fragmentShader.replace('#include <shadowmap_pars_fragment>',
                '#include <shadowmap_pars_fragment>\n#include <shadowmask_pars_fragment>');
            decl+='uniform vec4 pmSpec;\nuniform vec3 pmKey,pmRGB;\n';
            shader.uniforms.pmSpec={value:new T.Vector4(...s.slice(0,4))};
            shader.uniforms.pmKey={value:sun.dir};
            shader.uniforms.pmRGB={value:sun.rgb};
            if(ramp){
                decl+='uniform sampler2D pmRamp;\nvec3 pmToon(float v){float d=.5/float(textureSize(pmRamp,0).y);return texture2D(pmRamp,vec2(.5,clamp(v,d,1.-d))).rgb;}\n';
                shader.uniforms.pmRamp={value:ramp};
            }else{
                const [a,b,mid,width]=m.shared==null?ramps[0]:(ramps[m.shared]||white);
                decl+='uniform vec3 pmBright,pmDark;\nuniform vec2 pmBand;\n'+
                    'vec3 pmToon(float v){return mix(pmBright,pmDark,smoothstep(pmBand.x,pmBand.y,v));}\n';
                shader.uniforms.pmBright={value:new T.Color(a)};
                shader.uniforms.pmDark={value:new T.Color(b)};
                shader.uniforms.pmBand={value:new T.Vector2(mid-width,mid+width)};
            }
            body+='vec3 pmL=normalize(mat3(viewMatrix)*pmKey); float pmN=dot(normal,pmL);'+
                'float pmLit='+(receives?'getShadowMask()':'1.')+';'+
                'vec3 pmTone=mix(pmToon(.99),pmToon(.5-.5*pmN),pmLit);'+
                'float pmH=max(0.,dot(normal,normalize(pmL+normalize(vViewPosition))));'+
                'outgoingLight=diffuseColor.rgb*pmTone+totalEmissiveRadiance+max(pmSpec.rgb,vec3(0.))*pmRGB*pmLit*pow(pmH,max(1.,pmSpec.a));';
        }
        if(sphere){
            decl+='uniform sampler2D pmSphere;\n';
            shader.uniforms.pmSphere={value:sphere};
            body+='vec4 pmS=texture2D(pmSphere,clamp(vec2(.5)+normal.xy*vec2(.5,-.5),.001,.999));'+
                (m.env===1?'outgoingLight*=mix(vec3(1.),pmS.rgb,pmS.a);':'outgoingLight+=pmS.rgb*pmS.a;');
        }
        shader.fragmentShader=decl+shader.fragmentShader.replace('#include <envmap_fragment>',body);
    };
    mat.needsUpdate=true;
}

export function outlineMaterial(m){
    const s=m.shade;
    const edge=new T.MeshBasicMaterial({side:T.BackSide,opacity:clamp(s[10],0,1),transparent:s[10]<.99,
        color:new T.Color().setRGB(...s.slice(7,10)).convertSRGBToLinear()});
    edge.userData.draw=!!(m.f&16)&&s[11]>0&&s[10]>0&&m.c[3]>.9;
    edge.onBeforeCompile=shader=>{
        shader.uniforms.edgeWidth={value:.010*clamp(s[11],0,4)};
        shader.vertexShader='attribute float pmEdge;\nuniform float edgeWidth;\n'+
            shader.vertexShader.replace('#include <begin_vertex>','#include <begin_vertex>\ntransformed+=normal*edgeWidth*pmEdge;');
    };
    return edge;
}

export function setShadowFlags(mesh,mats){
    mesh.receiveShadow=mats.some(m=>m.f&8);
    mesh.castShadow=mats.some(m=>m.f&4);
    // A single SkinnedMesh can contain both casting and noncasting submeshes.
    // Three reuses the depth material, so restore the write flags after each group.
    let saved;
    mesh.onBeforeShadow=(_renderer,_object,_camera,_shadowCam,_geo,depth,group)=>{
        const i=group.materialIndex;
        if(!(mats[i].f&4)||mesh.material[i].opacity<.1){
            saved=[depth.colorWrite,depth.depthWrite];
            depth.colorWrite=depth.depthWrite=false;
        }
    };
    mesh.onAfterShadow=(_renderer,_object,_camera,_shadowCam,_geo,depth)=>{
        if(saved){[depth.colorWrite,depth.depthWrite]=saved;saved=null}
    };
}

export class SelfShadow{
    constructor(scene){
        // Zero intensity keeps the optional soft-light profile unchanged.
        this.light=new T.DirectionalLight(0xffffff,0);
        scene.add(this.light,this.light.target);
        this.anchor=new T.Vector3();
        this.right=new T.Vector3();this.up=new T.Vector3();
        this.light.shadow.autoUpdate=false;
    }
    configure(renderer,actor,quality,enabled){
        const lamp=this.light,shadow=lamp.shadow;
        const on=enabled&&!actor.lite&&actor.object.castShadow&&actor.object.receiveShadow;
        lamp.castShadow=renderer.shadowMap.enabled=!!on;
        if(!on){this.caster=null;return}
        renderer.shadowMap.type=T.PCFSoftShadowMap;
        const size=quality==='quality'?2048:1024;
        if(shadow.mapSize.x!==size){
            shadow.map?.dispose();shadow.map=null;shadow.mapSize.set(size,size);
        }
        // Orbit, crop and camera-only changes reuse the same world-space depth.
        // A new pose, light direction, solo group or alpha map invalidates it.
        if(shadow.map&&this.caster===actor.object.id&&this.revision===actor.shadowRevision)return;
        this.caster=actor.object.id;this.revision=actor.shadowRevision;
        shadow.needsUpdate=true;
        const key=actor.sun.dir,vertical=Math.abs(key.y)>.999;
        shadow.camera.up.set(0,vertical?0:1,vertical?1:0);
        this.right.crossVectors(shadow.camera.up,key).normalize();
        this.up.crossVectors(key,this.right);
        const h=clamp(actor.height,1,10000),radius=h*.78;
        const anchor=this.anchor,root=actor.lookup.get('センター')||actor.lookup.get('下半身');
        if(root)anchor.setFromMatrixPosition(root.matrixWorld);
        else anchor.set(0,h*.5,0);
        // Snap in light space to suppress crawling on sub-texel camera moves.
        const pitch=2*radius/size;
        for(const axis of [this.right,this.up]){
            const offset=anchor.dot(axis);
            anchor.addScaledVector(axis,Math.round(offset/pitch)*pitch-offset);
        }
        lamp.position.copy(anchor).addScaledVector(key,2*h);
        lamp.target.position.copy(anchor);
        lamp.updateMatrixWorld(true);lamp.target.updateMatrixWorld(true);
        const cam=shadow.camera;
        Object.assign(cam,{left:-radius,right:radius,bottom:-radius,top:radius,near:.05,far:h*4});
        cam.updateProjectionMatrix();
        shadow.normalBias=pitch*.85;shadow.bias=-.00031;
    }
    release(){
        const s=this.light.shadow;
        s.map?.dispose();s.map=null;this.caster=null;
    }
}
