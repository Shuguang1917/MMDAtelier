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
 

 // A sleeve inherits a helper rotated by IK. A chained grant follows it.
 const rig={iks:[{links:[{index:4}]},{links:[{index:7}]}],
     grants:[[2,1,-1],[5,4,1],[6,5,.8],[8,7,1]]};
 stage.actor.scheduleGrants.call(rig);
 check(rig.preGrants.length===1&&rig.preGrants[0][0]===2,'ordinary shoulder grant');
 check(rig.iks[0].grants.map(g=>g[0]).join(',')==='5,6'&&rig.iks[1].grants[0][0]===8,'post-IK sleeve grants');
 await click('audit');await alive(()=>$('.audit-table'),'audit');await click('adoptLock');await stable();
 await change('fit.simplify',true);await stable();
 check(S.p.fit.simplify,'reduction enabled');
 await alive(()=>$('#fit-detail').innerText.includes('精简到'),'sparse result');
 $('[data-key="fit.simplify"]').closest('label').scrollIntoView({block:'center'});
 await cap('智能精简');await exp('fitExport'); 
 const folder=S.history[0].folder;
 const eq=await call('files',{paths:[folder+'\\镜头.vmd']});
 check(eq[0].info.tracks.find(t=>t.id==='camera').count<241,'verified exported sparse camera');
 await log({sparse:eq[0].info});
 await click('resetFit');await stable();await select('modeTab','simple');

 await exp('fitExport');
 await select('kind','both');
 await change('fit.mode','2');await change('fit.zoom',1.1);await stable();
 await select('modeTab','adv');
 await change('fit.fov',2);await change('fit.range',true);
 await change('fit.from',32);await change('fit.to',115);await stable();
 check(S.p.fit.mode===2&&S.p.fit.kind==='both','adv settings');
 await exp('fitExport');
 await nav('timeline','#board');await cap('时间轴');
 await change('timeFile',S.p.paths.camera);await stable();
 await exp('exportSheet');
 await select('takeShot',1);await change('time.speed',1.25);await stable();
 await exp('writeTime');
 await nav('materials','#materials-table');await cap('材质分组');
 await change('allRows',true);
 await click('bulk');await change('groupName','自定义');await change('prefixText','车间');
 await click('applyBulk');await click('clearSelect');
 await select('editRow',2);await change('newName','护目镜');await change('keepRule',true);
 await click('confirmRow');
 await change('material.prefix','M_');
 await exp('csvMaterial');await exp('writeMaterial');
 await nav('textures','#tex-grid');await exp('texCSV');await exp('writeTex');
 await nav('mapping','#map-table');
 await select('mapTab','morph');
 await change('[data-key="mapGain"]',.82);await change('map.only',true);await exp('writeMap');
 await select('mapSide','blink');await exp('writeBlink');
 await nav('beat','#beat-list table');await exp('writeGrid');
 await nav('check','#diagnosis');await cap('工程体检');await exp('writeCheck');
 await nav('fit','#viewport canvas');
 const p=await import('./project.js');
 const m=await call('find',{motion:S.p.paths.motion,defaults:false});
 check(m.exact===S.p.paths.source,'ref match demo');
 await log({history:S.history.length});
 await cap('done');

 await select('modeTab','simple');await click('resetFit');await stable();
 await change('#frame',92);await select('compare','split');await click('theme');await cap('theme');
 await nav('mapping','#map-table');await click('openOverlay');await click('historyOverlay');await stable();await exp('saveOverlay');
 await nav('fit','#viewport canvas');await stable();
 check(stage.frame===92,'frame on return');
 await click('audit');await alive(()=>$('.audit-table'),'audit');await exp('auditExport');
 await click('theme');await select('compare','after');await change('#frame',0);await stable();

 await click('audit');await alive(()=>$('#trace-canvas'),'trace');await cap('曲线');
 const chart=$('#trace-canvas');
 chart.dispatchEvent(new KeyboardEvent('keydown',{key:'Home',bubbles:true}));
 chart.dispatchEvent(new KeyboardEvent('keydown',{key:'ArrowRight',shiftKey:true,bubbles:true}));
 check(+chart.getAttribute('aria-valuenow')===10,'keyboard audit selection');
 $('.trace-scale').click();await cap('精确曲线');
 chart.dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',bubbles:true}));await stable();
 check(stage.frame===10,'chart seek');
 await click('theme');await click('audit');await alive(()=>$('#trace-canvas'),'trace');await cap('暗色');
 const rect=$('#trace-canvas').getBoundingClientRect();
 $('#trace-canvas').dispatchEvent(new MouseEvent('click',{bubbles:true,clientX:rect.right-2,clientY:rect.top+18}));
 await stable();check(stage.frame===240,'end click');await click('theme');
 await change('#frame',0);

 await change('#frame',92);
 await select('compare','reference');
 await alive(()=>stage.refActor&&stage.compare==='reference'&&!S.task,'reference actor',22000);
 check(stage.refActor!==stage.actor&&stage.refFile!==stage.model,'distinct actors');
 check(stage.refMotion?.tracks.length,'reference motion');
 await cap('参考角色');
 const ratio=stage.actor.height/stage.refActor.height;
 await log({ratio,ref:stage.refActor.data.name,actor:stage.actor.data.name,refTracks:stage.refMotion.tracks.length});
 check(ratio>.65&&ratio<.85,'reference proportions');
 await change('fit.zoom',1.04);await stable();
 check(stage.compare==='reference'&&stage.refActor,'still in reference mode');
 await click('play');await wait(680);await click('play');
 check(stage.frame>=100,'reference playback');
 await size(775,601,1.1);await cap('narrow');
 await size(580,498,1.5);await cap('小窗口2');
 await select('compare','after');check(!stage.refActor,'release extra mesh');
 await size(1370,845);await click('resetFit');await stable();await change('#frame',0);
 await select('compare','reference');await alive(()=>stage.refActor,'reference2');
 await nav('materials','#materials-table');check(!stage.refActor,'released second PMX');
 await nav('fit','#viewport canvas');await stable();
 check(!errors.length,'unexpected errors');

 check(!errors.length,'Uncaught errors '+JSON.stringify(errors));
 await log({jobs:S.history.length,ok:true});

 await log('passed');
}catch(e){await log('FAIL '+String(e.stack||e));await rpc('qaShot',{name:'error'})}
await rpc('qaExit')
})();'Atelier UI test'
