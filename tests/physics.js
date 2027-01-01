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

 const project=await import('./project.js');
 const {PreviewClock}=await import('./performance.js');
 for(const hz of [15,24,30,60,120]){
    const clock=new PreviewClock(hz),frames=[];
    for(let i=0;i<240;i++){
        const f=clock.sample(i*1000/240,i/8);
        if(f!==null)frames.push(f);
    }
    check(frames.length===hz&&new Set(frames).size===hz,'sample count '+hz);
    if(hz>=60)check(frames[1]===30/hz,'interpolated time '+hz);
 }
 for(const refresh of [60,90,120]){
    const clock=new PreviewClock(120);
    for(let i=0;i<refresh;i++)clock.sample(i*1000/refresh,i*30/refresh);
    check(clock.refresh===refresh,'display budget '+refresh);
 }
 check(new PreviewClock(200).cap===30,'unsupported cap');
 await stage.actor.ready;await select('compare','split');await change('#frame',92);await cap('camera92');
 await select('compare','after');
 for(const hz of [60,120,30]){
    await click('palette');await select('prefTab','performance');
    await change('cfg.frameCap',hz);
    check(S.cfg.frameCap===hz,'frame cap setting');
    if(hz===120)await cap('fps120');
    await click('#modal [data-act=close]');await change('#frame',30);
    const seen=[],draw=stage.draw;
    stage.draw=function(){draw.call(this);if(this.playing)seen.push([this.frame,this.actor.bones.map(b=>b.matrixWorld.elements[12])])};
    await click('play');await wait(1350);await click('play');stage.draw=draw;
    const fractions=seen.filter(([f])=>!Number.isInteger(f)).length;
    const changed=seen.filter(([f,pose],i)=>i&&pose.some((x,j)=>Math.abs(x-seen[i-1][1][j])>1e-7)).length;
    await log({hz,count:seen.length,fractions,changed,first:seen[0]?.[0],last:seen.at(-1)?.[0]});
    check(seen.length>3&&changed>2&&Number.isInteger(stage.frame),'animation '+hz);
    check(hz>30?fractions>1:fractions===0,'subframe playback '+hz);
 }
 await change('#frame',0);
 const playMode=async mode=>{
    await click('palette');await select('prefTab','performance');
    if(S.cfg.performance!==mode)await select('quality',mode);
    await click('#modal [data-act=close]');
    await alive(()=>stage.actor?.data.quality===mode&&stage.actor.mapped&&stage.current&&$('#scene-loading[hidden]'),'quality '+mode,24000);
    await stable();
 };
 const sim=rate=>stage.state?.stats?.log?.some(x=>x.startsWith('Bullet 2.75')&&x.includes(rate+' Hz'));
 const glCheck=label=>{
    const gl=stage.renderer.getContext();
    check(gl.getError()===gl.NO_ERROR&&!stage.renderer.info.programs.some(p=>p.diagnostics?.runnable===false),label);
 };
 check(!S.p.fit.physics,'physics opt-in');
 await click('menu');await cap('wide-nav');
 check($('#rail').clientWidth>160,'wide navigation');
 await click('menu');
 await size(1080,760,.88);await click('menu');await cap('drawer');
 check($('#rail').clientWidth>160&&document.documentElement.hasAttribute('data-drawer'),'drawer navigation');
 await click('menu');await size(1370,845);
 await playMode('quality');
 await select('modeTab','adv');
 await change('fit.physics',true);
 await alive(()=>sim(60),'bullet preview',25000);
 const entry=stage.state.motion;
 check(entry!==stage.state.oldMotion&&!stage.state.error,'physics on adjusted side only');
 const frame=f=>{stage.frame=f;stage.draw()};
 const matrices=()=>stage.actor.bones.flatMap(b=>b.matrixWorld.elements);
 frame(60);
 const start=matrices();
 for(const f of [90,3,0,103,59,60])frame(f);
 check(matrices().every((v,i)=>Number.isFinite(v)&&Math.abs(v-start[i])<1e-6),'deterministic reverse seek');
 const lamp=stage.shadows.light;
 check(lamp.castShadow&&lamp.shadow.mapSize.x===2048&&stage.actor.outline?.visible,'quality shadow and edge');
 let casts=0;
 const mesh=stage.actor.object,old=mesh.onBeforeShadow;
 mesh.onBeforeShadow=(...args)=>{casts++;old(...args)};
 frame(60);frame(60);
 check(casts===0,'paused depth reuse');
 frame(61);check(casts>0,'pose invalidates depth');
 mesh.onBeforeShadow=old;
 await change('fit.physicsSteps','4');await alive(()=>sim(120),'120 Hz');
 check(stage.state.motion!==entry&&S.p.fit.physicsSteps===4,'frequency changes samples');
 await change('fit.physicsWarmup',0);await change('fit.physicsGravity',4.9);await change('fit.physicsFloor',false);
 await stable();await alive(()=>sim(120),'custom preview');
 const normalized=project.normalize(JSON.parse(JSON.stringify(S.p)));
 check(normalized.fit.physicsSteps===4&&normalized.fit.physicsWarmup===0&&normalized.fit.physicsGravity===4.9&&normalized.fit.physicsFloor===false,'project round trip');
 $('[data-key="fit.physicsSteps"]').closest('label').scrollIntoView({block:'center'});
 await cap('physics-controls');await exp('fitExport');
 await change('fit.physicsSteps','1');await alive(()=>sim(30),'30 Hz');
 await select('compare','split');await change('#frame',60);await stable();await cap('physics-split');glCheck('split');
 await select('compare','after');
 await click('play');await wait(980);await click('play');check(stage.frame>62,'animated preview');
 await click('palette');await select('prefTab','performance');
 await change('cfg.selfShadow',false);check(!lamp.castShadow,'live shadow off');
 await change('cfg.selfShadow',true);check(lamp.castShadow,'live shadow on');
 await change('cfg.mmdLook',false);
 check(!stage.actor.classic&&!stage.actor.outline.visible&&!lamp.castShadow,'soft light');
 await change('cfg.mmdLook',true);check(lamp.castShadow&&stage.actor.outline.visible,'classic restored');
 await click('#modal [data-act=close]');
 // Exercise the same typed arrays as the VMD cache. An overhead light and a
 // zero vector must produce valid matrices even at the transition.
 stage.lightKeys=new Float32Array([0,1,0,0,0,-1,0,10,0,0,1,0,1,0]);
 stage.shadowKeys=new Float32Array([0,1,2,0,8,2]);
 frame(0);check(lamp.castShadow&&stage.actor.sun.dir.y===1,'overhead light');
 frame(5);check(!lamp.castShadow&&Math.abs(stage.actor.sun.rgb.x-.5)<1e-6&&Math.abs(stage.actor.sun.rgb.z-.5)<1e-6,'VMD light interpolation and off');
 frame(10);check(lamp.castShadow&&stage.actor.sun.dir.y===-1&&lamp.shadow.matrix.elements.every(Number.isFinite),'VMD shadow on');
 stage.lightKeys=stage.shadowKeys=null;frame(12);
 check(Math.abs(stage.actor.sun.rgb.x-154/255)<1e-7,'default light');glCheck('lighting');
 await playMode('lite');frame(20);
 check(!lamp.castShadow&&!stage.actor.outline&&sim(30),'lite omits extra passes');
 await playMode('skeleton');frame(30);
 check(stage.actor.wire&&stage.state.error.includes('骨架'),'wire fallback');
 await playMode('quality');check(sim(30),'restore physics');
 if(!$('[data-key="fit.physics"]'))await select('modeTab','adv');
 await change('fit.physics',false);await alive(()=>!sim(30),'off');
 check(stage.state.motion===stage.state.oldMotion&&!$('[data-key="fit.physicsGravity"]'),'restore unmodified motion');
 check(!errors.length,'runtime errors '+JSON.stringify(errors));
 await log({casts,gl:stage.renderer.getContext().getError(),version:S.boot.version});
 await log('passed');
}catch(e){await log('FAIL '+String(e.stack||e));await rpc('qaShot',{name:'error'})}
await rpc('qaExit')
})();'Atelier UI test'
