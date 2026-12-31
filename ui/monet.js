import {S,call,native,meta,store,clamp} from './common.js';

export const defaults=['#7456D3','#008675','#B24D7F','#286FC2','#C05327','#587220','#535A72'];
export const styles=[['tonal','柔和','filter_vintage'],['vivid','鲜明','local_fire_department'],['expressive','表现','interests'],['neutral','素雅','eco'],['mono','单色','contrast']];
export const sources=[['model','目标角色','view_in_ar'],['image','图片','image'],['system','系统色','desktop_windows'],['wallpaper','壁纸','wallpaper'],['fixed','固定色','colorize']];
const valid=s=>typeof s==='string'&&/^#[0-9a-f]{6}$/i.test(s);
const clean=a=>Array.isArray(a)?[...new Set(a.filter(valid).map(s=>s.toUpperCase()))].slice(0,8):[];
const root=document.documentElement,queries=new Map(),themes=new Map(),palettes=new Map(),previous=new Map();
let worker=null,task=0,endTimer=null,plain=false,revision=0,sourceId=0,lastKey='',wallpaperId='',activeActor=null;
const state={seed:defaults[0],choices:[],label:'等待本机取色',busy:false,error:'',method:'worker'};
export const current=()=>({...state,choices:[...state.choices]});
function changed(){document.dispatchEvent(new CustomEvent('palettechange'))}
export function migrate(old){
    const c=S.cfg;
    if(!old.colorSource&&['mint','berry'].includes(old.accent)){
        c.colorSource='fixed';c.seed=defaults[old.accent==='mint'?1:2];
    }
    c.favorites=clean(c.favorites);
    c.imageSeeds=clean(c.imageSeeds);
    if(!valid(c.seed))c.seed=defaults[0];
    if(!styles.some(([k])=>k===c.colorStyle))c.colorStyle='tonal';
    if(!sources.some(([k])=>k===c.colorSource))c.colorSource='model';
    if(c.colorSource==='image'&&!c.imageSeeds.length)c.colorSource='model';
    state.seed=c.seed;root.dataset.accent='monet';
}
async function fallback(op,payload){
    const m=await import('./monet.core.js');
    return op==='extract'?m.extract(payload):m.colors(payload);
}
function failed(){
    plain=true;state.method='module';worker?.terminate();worker=null;
    for(const req of queries.values()){clearTimeout(req.timeout);req.resolve(fallback(req.op,req.payload))}
    queries.clear();
}
export function calculate(op,payload){
    if(plain)return fallback(op,payload);
    clearTimeout(endTimer);
    if(!worker){
        try{
            worker=new Worker(new URL('./monet.worker.js',import.meta.url),{type:'module',name:'Atelier Monet'});
            worker.onerror=e=>{e.preventDefault();failed()};
            worker.onmessage=({data:{id,data,error}})=>{
                const req=queries.get(id);if(!req)return;
                clearTimeout(req.timeout);queries.delete(id);
                if(error)req.reject(new Error(error));else req.resolve(data);
                if(!queries.size)endTimer=setTimeout(()=>{worker?.terminate();worker=null},18000);
            };
        }catch{failed();return fallback(op,payload)}
    }
    return new Promise((resolve,reject)=>{
        const id=++task,timeout=setTimeout(failed,12000);
        queries.set(id,{resolve,reject,timeout,op,payload});
        worker.postMessage({id,op,payload});
    });
}
function bounded(map,key,val,max){
    map.set(key,val);if(map.size>max)map.delete(map.keys().next().value);
}
export async function apply(force=false){
    const c=S.cfg,dark=root.dataset.theme==='dark',seed=state.seed;
    const payload={seed,dark,style:c.colorStyle,contrast:!!c.strongContrast||!!S.device?.contrast};
    const key=JSON.stringify(payload);
    if(!force&&lastKey===key)return;
    lastKey=key;
    const ticket=++revision;
    try{
        const result=themes.get(key)||await calculate('colors',payload);
        if(!themes.has(key))bounded(themes,key,result,20);
        if(ticket!==revision)return;
        for(const [k,v] of Object.entries(result))root.style.setProperty('--'+k,v);
        root.style.setProperty('--seed',seed);root.dataset.monet=c.colorStyle;root.dataset.strong=payload.contrast;
        changed();
    }catch{
        if(ticket!==revision)return;
        lastKey='';state.error='动态配色暂时不可用，保留当前配色。';changed();
    }
}
function take(list,label){
    const a=clean(list);
    state.choices=a;state.seed=a[0]||defaults[0];state.label=label;state.error='';state.busy=false;
    changed();return apply();
}
export function modelSample(actor){
    const m=actor?.data||meta('target');
    if(!m)return [];
    const rows=actor&&!m.wire?m.mats.filter(r=>r.n>0&&r.c[3]>.1).map(r=>({
        weights:r.n,base:r.c.slice(0,3).map(v=>Math.round(clamp(v,0,1)*255)),pix:actor.textures.get(r.tex||(r.env===1?r.sphere:''))?.userData.samples
    })):(m.colors||[]).map(([r,g,b,n])=>({weights:n,base:[r,g,b]}));
    rows.sort((a,b)=>b.weights-a.weights);rows.length=Math.min(rows.length,96);
    const mass=rows.reduce((s,r)=>s+Math.sqrt(r.weights),0);
    const out=[];
    if(!mass)return out;
    for(const {weights,base,pix} of rows){
        const n=Math.max(1,Math.round((pix?3600:1600)*Math.sqrt(weights)/mass));
        const [r,g,b]=base;
        if(!pix?.length){
            for(let i=0;i<n;i++)out.push(r*65536+g*256+b);
        }else{
            for(let j=0;j<n;j++){
                const i=4*((j*977+137)%4096);
                if(pix[i+3]<128)continue;
                // Shade only the palette sample. The original material and bitmap are untouched.
                const channel=(x,y)=>Math.round(x*Math.sqrt(y/255));
                out.push((channel(pix[i],r)<<16)|(channel(pix[i+1],g)<<8)|channel(pix[i+2],b));
            }
        }
    }
    return out;
}
let currentSource='';
export async function sync(force=false){
    const target=S.p.paths?.target,source=S.cfg.colorSource;
    const actor=activeActor&&!activeActor.dead&&activeActor.data.sha===S.meta[target]?.info?.sha?activeActor:null;
    const detailed=actor&&actor.mapped&&!actor.data.wire&&actor.textures.size>0;
    const targetId=S.meta[target]?.info?.sha||'empty';
    const known=previous.get(targetId);
    const key=source==='model'?(detailed?targetId+':'+actor.key:known&&palettes.has(known)?known:targetId+':diffuse'):source==='fixed'?S.cfg.seed:source;
    const sourceKey=source+'|'+key;
    if(!force&&sourceKey===currentSource)return apply();
    currentSource=sourceKey;
    const token=++sourceId;
    state.busy=true;state.error='';changed();
    try{
        if(source==='fixed')return await take([S.cfg.seed],'已锁定主题色');
        if(source==='image')return await take(S.cfg.imageSeeds,'自选图片 · 本地色板');
        if(source==='system'){
            const accent=await native('accent');
            if(token===sourceId)return await take([accent],'跟随 Windows 主题色');
            return;
        }
        if(source==='wallpaper'){
            const {path,stamp}=await native('wallpaper');
            if(token!==sourceId)return;
            if(wallpaperId===stamp&&state.label==='当前桌面壁纸'&&state.choices.length){
                state.busy=false;changed();return apply();
            }
            const seeds=await sample(path);
            if(token===sourceId){wallpaperId=stamp;return await take(seeds,'当前桌面壁纸')}
            return;
        }
        if(!target||!S.meta[target]?.info)return await take([defaults[0]],'添加角色后自动取色');
        const cached=palettes.get(key);
        let seeds=cached;
        if(!seeds){
            const pixels=modelSample(detailed?actor:null);
            seeds=pixels.length?await calculate('extract',pixels):[];
            if(token!==sourceId)return;
            bounded(palettes,key,seeds,16);
            if(detailed)bounded(previous,targetId,key,8);
        }
        if(token===sourceId)return await take(seeds,(!seeds.length?'默认配色':!key.endsWith(':diffuse')?'角色贴图':'角色材质')+' · '+(meta('target')?.name||'目标角色'));
    }catch(e){
        if(token!==sourceId)return;
        state.error=e.message||'取色失败';state.busy=false;
        state.label='已保留当前色板';currentSource='';changed();await apply();
    }
}
export function actorReady(actor){
    activeActor=actor;
    if(actor&&S.cfg.colorSource==='model')sync();
}
export async function sample(path){
    const seeds=await calculate('extract',await call('sampleColor',{path}));
    if(!clean(seeds).length)throw new Error('没有找到可用的颜色');
    return clean(seeds);
}
export async function useImage(path){
    const token=++sourceId;
    state.busy=true;state.error='';changed();
    try{
        const seeds=await sample(path);
        if(token!==sourceId)return false;
        S.cfg.imageSeeds=seeds;S.cfg.colorSource='image';store('cfg',S.cfg);
        await sync(true);return true;
    }catch(e){
        if(token===sourceId){currentSource='';state.busy=false;state.error=e.message;changed()}
        return false;
    }
}
export function lock(seed){
    if(!valid(seed))throw new Error('请输入 6 位十六进制颜色，例如 #5D6CCD');
    S.cfg.seed=seed.toUpperCase();S.cfg.colorSource='fixed';store('cfg',S.cfg);
    return sync(true);
}
export function favorite(seed){
    if(!valid(seed))return;
    const arr=S.cfg.favorites;
    S.cfg.favorites=arr.includes(seed)?arr.filter(v=>v!==seed):[seed,...arr].slice(0,8);
    store('cfg',S.cfg);changed();
}
let focusTimer;
window.addEventListener('focus',()=>{
    clearTimeout(focusTimer);
    focusTimer=setTimeout(()=>{
        if(S.boot&&['system','wallpaper'].includes(S.cfg.colorSource)&&!state.busy)sync(true);
    },480);
});

