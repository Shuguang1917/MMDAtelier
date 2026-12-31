(async()=>{
let num=710000,web=chrome.webview;
function rpc(op,args={}){
 const id=++num;
 return new Promise((res,rej)=>{
  function handler(e){if(e.data.id===id){web.removeEventListener('message',handler);e.data.data.ok?res(e.data.data.result):rej(e.data.data.error)}}
  web.addEventListener('message',handler);web.postMessage({id,op:'native.'+op,args})
 })
}
const log=msg=>rpc('qaLog',{msg});
const wait=ms=>new Promise(r=>setTimeout(r,ms));
const $=s=>document.querySelector(s),$$=s=>[...document.querySelectorAll(s)];
const alive=async (fn,label,ms=9000)=>{
 const start=performance.now();
 while(!fn()){if(performance.now()-start>ms)throw new Error(label+' · timeout · '+document.body.innerText.slice(-350));await wait(40)}
};
const errors=[];
window.addEventListener('error',e=>{errors.push(e.message);log(e.message+' '+e.filename+' '+e.lineno)});
window.addEventListener('unhandledrejection',e=>{errors.push(e.reason?.message);log(String(e.reason?.stack||e.reason))});
try{
 const lib=await import('./common.js');
 const {S,call}=lib;
 for(const name of ['scene','project','fit','materials','timeline','check','beat','tools','mapping','app'])try{await import('./'+name+'.js')}catch(e){await log('import '+name+': '+e.stack)}
 const {stage}=await import('./scene.js');
 const stable=async()=>{await wait(110);await alive(()=>$('#working').hidden&&!S.task,'stable',45000);await document.fonts.ready;await wait(140)};
 const click=async(sel,after=null)=>{
    const s=sel.startsWith('#')||sel.startsWith('.')||sel.startsWith('[')?sel:'[data-act="'+sel+'"]';
    const el=$(s);if(!el)throw Error('No button '+sel);
    if(el.disabled)throw Error('Disabled button '+sel);
    el.click();if(after)await alive(()=>$(after),'after '+sel);await wait(80);
 };
 const change=async(key,val)=>{
   let el=$(key.startsWith('#')||key.startsWith('[')?key:'[data-key="'+key+'"]');if(!el)throw Error('No input '+key);
   if(typeof val==='boolean')el.checked=val;else el.value=val;
   el.dispatchEvent(new Event('input',{bubbles:true}));el.dispatchEvent(new Event('change',{bubbles:true}));await wait(50);
 };
 const nav=async(k,sel)=>{await click('[data-act=go][data-v='+k+']');await alive(()=>$(sel),'nav '+k,35000);await stable()};
 const cap=async name=>{
   await stable();let problems=[];
   for(let el of $$('#shell,#rail,#bar,#main,.split,.card,.panel-head,.panel-body,.panel-foot,.modal-main,.modal-foot,.btn,.chip,.nav,.seg,.clip-editor,.table-head,.field,.select,.icon,.row,.section,.between,.data-head,.asset,#viewport,.transport,.time-track,.heading,.grid2,.grid3,.stack,.tools-left,.data-panel,.report-item,.health-summary')){
     if(el.offsetWidth&&el.scrollWidth>el.clientWidth+3&&!el.matches('.clip,[hidden]'))problems.push([el.className,el.id,el.clientWidth,el.scrollWidth,el.textContent.slice(0,25)]);
   }
   await log({name,dpr:devicePixelRatio,w:innerWidth,h:innerHeight,problems:problems.slice(0,10),errors,view:$('#stage-notice')?.innerText,toast:$('#toasts')?.innerText});
   await rpc('qaShot',{name});
 };
 const size=async(w,h,z=.65)=>{
   await rpc('zoom',{value:z});await wait(180);
   await rpc('qaSize',{w:Math.round(w*devicePixelRatio),h:Math.round(h*devicePixelRatio)});await wait(240);
 };
 const check=(v,label)=>{if(!v)throw Error(label)};
 const select=async (a,v)=>click('[data-act="'+a+'"][data-v="'+v+'"]');
 const exp=async a=>{await click(a);await alive(()=>$('#modal.result[open]'),'export '+a,45000);await log({job:a,output:S.history[0]});await click('#modal [data-act=close]')};
 await alive(()=>S.boot&&$('#scene-loading[hidden]')&&stage.actor,'startup',20000);
 await stable();
 await size(1370,845);
 const m=await import('./monet.js'),perf=await import('./performance.js');
const bar=()=>$('#modal[open].preferences');
await stage.actor.ready;await alive(()=>!m.current().busy,'startup seed');
const label=m.current().label;
check(m.current().method==='worker'&&label.startsWith('角色'),'source');
const fg={'ink':'panel','text':'sub','muted':'panel','on':'primary','deep':'tint','primary':'panel','altInk':'altTint'};
const L=hex=>{const rgb=hex.slice(1).match(/../g).map(c=>parseInt(c,16)/255).map(s=>s<=.04045?s/12.92:Math.pow((s+.055)/1.055,2.4));return .2126*rgb[0]+.7152*rgb[1]+.0722*rgb[2]};
let min=100,n=0,low=[];
const t0=performance.now();
for(const seed of ['#F3D527','#00503D','#000000','#FFFFFF','#808080','#007FFF','#9E094B','#E70247','#00FDD8','#402BDD']){
  for(const [style] of m.styles)for(const dark of [true,false])for(const contrast of [true,false]){
    const t=await m.calculate('colors',{seed,dark,style,contrast});
    for(const [k,v] of Object.entries(fg)){
        const l=L(t[k]),r=L(t[v]),ratio=(Math.max(l,r)+.05)/(Math.min(l,r)+.05);
        if(!(ratio>=4.5))low.push({seed,k,v,style,dark,ratio});min=Math.min(min,ratio);n++;
    }
  }
}
await log({n,min,worst:low.slice(0,3),ms:Math.round(performance.now()-t0)});check(low.length===0,'contrast '+min);
let same=[];
for(let i=0;i<5;i++)same.push((await m.calculate('extract',[0x22aa11,0x22aa11,0x22aa11,0xffffff,0x222222,0x26367f])).join('|'));
check(new Set(same).size===1,'unstable palette');
let f=new perf.FrameBudget();
for(let j=1;j<=100;j++)f.sample(j*60,30);
check(f.ratio<.75,'did not downshift');
for(let j=1;j<=330;j++)f.sample(6000+j*33.34,30);
check(f.ratio>.65,'did not recover');
const old=S.device;S.device={cores:2,ram:4096,free:1234};check(perf.profile()==='skeleton','4GB');
S.device={cores:4,ram:8092,free:1638};check(perf.profile()==='lite','8GB');S.device=old;
await click('palette');await select('prefTheme','light');await select('colorStyle','vivid');
await click('favorite');check(S.cfg.favorites.includes(m.current().seed),'favorite');
await select('colorSource','system');await alive(()=>!m.current().busy,'system');check(m.current().seed===(await rpc('accent')).toUpperCase(),'system seed');
const path=S.boot.base+'\\sample\\Lumi_coat.png';
check(await m.useImage(path),'image');let im=m.current().seed;
check(im.startsWith('#')&&S.cfg.imageSeeds.length>0&&!localStorage.getItem('cfg').includes(path),'palette');
check(!(await m.useImage(S.boot.base+'\\sample\\Step.vmd'))&&im===m.current().seed,'bad image retention');
await m.sync(true);
await select('colorSource','fixed');check(S.cfg.seed===im,'lock');
await change('#seed-value','#1A7D82');await click('useHex');await alive(()=>m.current().seed==='#1A7D82','manual');
await change('cfg.strongContrast',true);
await select('prefTheme','dark');await cap('Monet');
await select('prefTab','performance');await select('quality','skeleton');await alive(()=>stage.actor?.wire&&stage.actor?.mapped,'wire');
await change('cfg.monitor',true);await change('cfg.frameCap',15);
await click('#modal [data-act=close]');await click('play');await wait(1580);await click('play');
check(stage.frame>32&&stage.frame<70,'playback clock drift');
await select('compare','split');await select('compare','reference');
await alive(()=>stage.refActor?.wire&&stage.compare==='reference','wire ref');
check(stage.actor.data.nv===0&&stage.actor.textures.size===0,'wire resources');
await cap('双骨架');await select('compare','after');await exp('fitExport');
for (const mode of ['lite','quality','auto']){
    await click('performance');await select('quality',mode);await click('#modal [data-act=close]');
    await alive(()=>stage.actor?.data?.quality===perf.profile()&&stage.actor.mapped,'profile '+mode);
    check(stage.actor.textures.size===2,'texture count');check(m.current().seed==='#1A7D82','seed retention');
}
await click('palette');await select('colorSource','model');await alive(()=>!m.current().busy,'theme');
await select('prefTheme','light');await select('colorStyle','tonal');await cap('配色');
await select('prefTab','performance');await cap('预览设置');
await select('prefTab','workspace');await cap('工作区');
await click('#modal [data-act=close]');
const stats=stage.renderer.info;
check(!stage.renderer.getContext().getError()&&!stats.programs.some(p=>p.diagnostics?.runnable===false),'webgl');
await log({errors,programs:stats.programs.length,geometries:stats.memory.geometries,textures:stats.memory.textures,colors:m.current()});
check(!errors.length,'runtime errors');

 await log('passed');
}catch(e){await log('FAIL '+String(e.stack||e));await rpc('qaShot',{name:'error'})}
await rpc('qaExit')
})();'Atelier UI test'
