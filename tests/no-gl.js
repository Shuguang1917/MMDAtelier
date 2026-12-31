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
 const perf=await import('./performance.js');
await log({wire:stage.actor.wire,noGL:S.noGL,p:perf.profile(),mode:S.cfg.performance});
check(stage.actor.wire&&S.noGL&&perf.profile()==='skeleton','fallback');
await click('play');await wait(1400);await click('play');check(stage.frame>18,'clock');
await select('compare','reference');await alive(()=>stage.refActor?.wire,'joint reference');await cap('无硬件');
await exp('fitExport');await nav('materials','#materials-table');check($('[data-thumb]'),'material table');await cap('无硬件材质');check(!errors.length,'runtime errors');
 await log('passed');
}catch(e){await log('FAIL '+String(e.stack||e));await rpc('qaShot',{name:'error'})}
await rpc('qaExit')
})();'Atelier UI test'
