// Low-memory joint preview. Uses the same posed PMX matrices, IK and camera as
// the skinned view. The shapes are guides, not a collision or silhouette test.
import {Vector3} from './vendor/three.js';
import {clamp} from './common.js';
const q=new Vector3();
const chain=[
    ['下半身','上半身','上半身2','上半身3','首','頭'],
    ['左腕','右腕'],['左足','右足'],
    ...['左','右'].flatMap(s=>[['首',s+'肩',s+'腕',s+'ひじ',s+'手首'],['下半身',s+'足',s+'ひざ',s+'足首',s+'つま先']])
];
const roles=['頭','左目','右目','センター',...new Set(chain.flat())];
function color(name,def){
    return document.documentElement.style.getPropertyValue('--'+name)||def;
}
export class JointView{
    constructor(){
        this.canvas=document.createElement('canvas');
        this.ctx=this.canvas.getContext('2d',{alpha:true});
    }
    begin(w,h,ratio){
        const c=this.canvas,ctx=this.ctx;
        const fw=Math.max(1,Math.round(w*ratio)),fh=Math.max(1,Math.round(h*ratio));
        if(fw!==c.width||fh!==c.height){c.width=fw;c.height=fh}
        ctx.setTransform(fw/w,0,0,fh/h,0,0);
        ctx.clearRect(0,0,w,h);ctx.lineCap='round';ctx.lineJoin='round';
        this.w=w;this.h=h;
    }
    render(a,cam,left=0,right=this.w){
        if(!a.object.visible||left>=right)return;
        const g=this.ctx,w=this.w,h=this.h;
        const project=p=>{
            p.project(cam);
            return p.z>=-1&&p.z<=1&&Math.abs(p.x)<20&&Math.abs(p.y)<20?[(p.x+1)*w*.5,(1-p.y)*h*.5,p.z]:null;
        };
        const nodes={};
        for(const key of roles){
            const b=a.lookup.get(key);
            if(b)nodes[key]=project(q.setFromMatrixPosition(b.matrixWorld));
        }
        const center=nodes['上半身']||nodes['センター']||nodes['頭'];
        const distance=Math.abs(q.setFromMatrixPosition(a.lookup.get('頭')?.matrixWorld||a.object.matrixWorld).applyMatrix4(cam.matrixWorldInverse).z);
        const span=h*.5*cam.projectionMatrix.elements[5]*a.height/(cam.isPerspectiveCamera?Math.max(.01,distance):1);
        const width=clamp(span*.018,2,15);
        const main=color('skeleton','#5845bc'),side=color('skeletonSide','#80536e'),light=color('panel','#fff');
        const dot=(p,r,fill,stroke,border=1)=>{
            if(!p||!Number.isFinite(r))return;
            g.beginPath();g.arc(p[0],p[1],r,0,Math.PI*2);
            g.fillStyle=fill;g.fill();
            if(stroke){g.strokeStyle=stroke;g.lineWidth=border;g.stroke()}
        };
        const line=(p,b,t,c)=>{
            if(!p||!b)return;
            g.strokeStyle=c;g.lineWidth=t;
            g.beginPath();g.moveTo(p[0],p[1]);g.lineTo(b[0],b[1]);g.stroke();
        };
        g.save();
        g.beginPath();g.rect(left,0,right-left,h);g.clip();
        const hull=['左腕','右腕','右足','左足'].map(k=>nodes[k]);
        if(hull.every(Boolean)){
            g.beginPath();g.moveTo(...hull[0].slice(0,2));
            for(let i=1;i<4;i++)g.lineTo(hull[i][0],hull[i][1]);
            g.closePath();g.fillStyle=main+'32';g.fill();
        }
        const edges=[];
        for(const [i,path] of chain.entries()){
            let prev=null;
            for(const name of path){
                if(!a.lookup.has(name))continue;
                const next=nodes[name];
                if(prev&&next)edges.push({p:prev,b:next,d:prev[2]+next[2],c:i>4?side:main});
                prev=next;
            }
        }
        if(!edges.length){
            // Non-standard rigs can still be inspected without a GPU.
            for(const bone of a.bones.slice(0,600)){
                if(!bone.parent?.isBone)continue;
                const b=project(q.setFromMatrixPosition(bone.matrixWorld));
                const p=project(q.setFromMatrixPosition(bone.parent.matrixWorld));
                if(b&&p){line(b,p,1.3,main);dot(p,2,side)}
            }
        }else{
            for(const {p,b,c} of edges.sort((x,y)=>y.d-x.d)){
                line(p,b,width+2.5,light);line(p,b,width,c);
            }
            for(const name of new Set(chain.flat())){
                if(name==='頭')continue;
                dot(nodes[name],width*.82,light,name[0]==='右'?side:main,Math.max(1.5,width*.32));
            }
            if(center)dot(center,width*.52,main);
            const head=nodes['頭'],eyes=['左目','右目'].map(k=>nodes[k]);
            if(head){
                const mid=eyes.every(Boolean)?[(eyes[0][0]+eyes[1][0])/2,(eyes[0][1]+eyes[1][1])/2]:head;
                const radius=clamp(Math.max(span*.061,Math.hypot(mid[0]-head[0],mid[1]-head[1])*1.15),5,Math.max(w,h));
                dot(mid,radius,light,main,Math.max(2,width*.61));
                dot(mid,radius*.84,main+'22');
                for(const eye of eyes)dot(eye,Math.max(width*.48,radius*.08),main);
            }
        }
        g.restore();
    }
}

