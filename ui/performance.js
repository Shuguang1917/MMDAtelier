import {S,meta,clamp} from './common.js';

export const frameCaps=[120,60,30,24,15];

// Skip missed presentation slots. The source clock always uses 30 VMD frames/s.
export class PreviewClock{
    constructor(cap){
        this.cap=frameCaps.includes(+cap)?+cap:30;
        this.next=null;
        this.lastTick=null;
        this.refresh=60;
    }
    sample(t,source){
        // An upper limit of 120 on a 60 Hz display should not progressively
        // halve the drawing resolution. Estimate available presentation slots
        // from animation callbacks, independently of skipped source frames.
        if(this.lastTick!==null){
            const dt=t-this.lastTick;
            if(dt>=4)this.refresh=Math.max(this.refresh,Math.round(1000/dt));
        }
        this.lastTick=t;
        const step=1000/this.cap;
        if(this.next!==null&&t+.45<this.next)return null;
        this.next=this.next===null||t-this.next>=step?t+step:this.next+step;
        const f=Math.max(0,source);
        return this.cap>30?f:Math.floor(f+1e-6);
    }
}

export const profiles=[
    ['auto','自动','auto_awesome','根据设备、模型和播放负载调整'],
    ['lite','流畅','speed','小贴图，降低像素密度与显存占用'],
    ['skeleton','骨架','accessibility_new','只绘制骨骼与构图，无需 WebGL'],
    ['quality','精细','high_quality','清晰度优先，适合检查材质细节']
];

export function profile(){
    if(S.noGL)return 'skeleton';
    const requested=S.cfg.performance;
    if(requested!=='auto'&&profiles.some(([k])=>k===requested))return requested;
    const {ram,free,cores}=S.device||{};
    const {vertices=0,materials=0,textures=0,bones=0}=S.p?.paths?meta('target')||{}:{};
    if(vertices>1100000||materials>3000||textures>1024)return 'skeleton';
    if((ram>0&&ram<4800)||(free>0&&free<720&&vertices>200000))return 'skeleton';
    const modest=(ram>0&&ram<8750)||(free>0&&free<1540)||(cores>0&&cores<=4);
    return modest||vertices>=190000||materials>=160||textures>68||bones>=1600?'lite':'auto';
}
export function renderOptions(material=false){
    const p=profile();
    const quality=material&&p==='skeleton'&&!S.noGL?'lite':p;
    return {quality,deferTextures:quality!=='skeleton'};
}
export function profileName(q){
    return q==='auto'?'均衡':profiles.find(([key])=>key===q)?.[1]||'均衡';
}
export function setBudget(){
    const mode=profile(),root=document.documentElement;
    root.dataset.performance=mode;
    root.dataset.reduce=!!S.cfg.reduce||['lite','skeleton'].includes(mode)||matchMedia('(prefers-reduced-motion: reduce)').matches;
}
export class FrameBudget {
    reset(){
        this.last=0;this.frames=0;this.drops=0;this.good=0;this.start=0;
        this.fps=0;this.ratio=1;this.elapsed=0;this.slow=0;
    }
    constructor(){this.reset()}
    // Sample wall time once per distinct frame. Always leave the timeline at
    // 30 fps, even if we intentionally display fewer frames on a slow machine.
    sample(t,target=30){
        if(!this.start){this.start=this.last=t;return false}
        const dt=t-this.last,ideal=1000/target;
        this.frames++;this.last=t;
        if(dt>ideal*1.5+2)this.drops++;
        if(t-this.start<950)return false;
        this.fps=Math.round(1000*this.frames/(t-this.start));
        if(this.fps<target*.86||this.drops>this.frames*.13){
            this.slow++;this.good=0;
            if(this.slow>=1)this.ratio=clamp(this.ratio-.16,.52,1);
        }else{
            this.slow=0;
            if(this.fps>=target*.96&&this.drops<2&&++this.good>=4){
                this.ratio=Math.min(1,this.ratio+.08);this.good=0;
            }
        }
        this.frames=0;this.drops=0;this.start=t;
        return true;
    }
}

