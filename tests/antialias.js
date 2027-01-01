(async()=>{
let id=800000;
const web=chrome.webview;
function rpc(op,args={}){
    const ticket=++id;
    return new Promise((resolve,reject)=>{
        function response({data}){
            if(data.id!==ticket)return;
            web.removeEventListener('message',response);
            data.data.ok?resolve(data.data.result):reject(data.data.error);
        }
        web.addEventListener('message',response);
        web.postMessage({id:ticket,op:'native.'+op,args});
    });
}
const wait=ms=>new Promise(r=>setTimeout(r,ms));
const log=msg=>rpc('qaLog',{msg});
const $=s=>document.querySelector(s);
const check=(v,label)=>{if(!v)throw Error(label)};
const errors=[];
addEventListener('error',e=>errors.push(e.message));
addEventListener('unhandledrejection',e=>errors.push(String(e.reason)));
try{
    const {S}=await import('./common.js'),{stage}=await import('./scene.js'),T=await import('./vendor/three.js');
    async function ready(){
        for(let i=0;i<500;i++){
            if(S.boot&&stage.actor?.mapped&&stage.current&&(S.page==='materials'?stage.target===$('#model-inspect'):$('#scene-loading[hidden]'))&&!S.task){
                await wait(110);
                return;
            }
            await wait(50);
        }
        throw Error('preview timeout');
    }
    async function click(act,v){
        const suffix=v?'[data-v="'+v+'"]':'';
        const el=$('[data-act="'+act+'"]'+suffix);check(el&&!el.disabled,act);
        el.click();await wait(100);
    }
    async function open(){
        await click('palette');await click('prefTab','performance');
    }
    async function close(){
        $('#modal [data-act=close]').click();await ready();
    }
    const field=()=>$('[data-key="cfg.antialias"]');
    async function set(value){
        await open();
        const el=field();check(el&&!el.disabled,'editable AA control');
        el.value=value;el.dispatchEvent(new Event('change',{bubbles:true}));
        await wait(100);
        check(S.cfg.antialias===value,'setting '+value);
        await close();
    }
    // Measure sub-pixel coverage on a rotated opaque edge in the real canvas.
    function coverage(){
        const r=stage.renderer,gl=r.getContext(),s=new T.Scene();
        const object=new T.Mesh(new T.PlaneGeometry(1,1),new T.MeshBasicMaterial({color:0xffffff}));
        object.rotation.z=.387;s.add(object);
        const c=new T.OrthographicCamera(-1,1,1,-1,.1,10);
        c.position.z=1;
        r.setScissorTest(false);r.clear();r.render(s,c);
        const w=gl.drawingBufferWidth,h=gl.drawingBufferHeight,rgba=new Uint8Array(4*w*h);
        gl.readPixels(0,0,w,h,gl.RGBA,gl.UNSIGNED_BYTE,rgba);
        let partial=0,opaque=0;
        for(let i=3;i<rgba.length;i+=4){
            if(rgba[i]===255)opaque++;
            else if(rgba[i])partial++;
        }
        check(opaque>w*h*.20&&opaque<w*h*.30,'area');
        object.geometry.dispose();object.material.dispose();
        stage.draw();
        check(!gl.getError()&&!gl.isContextLost(),'WebGL');
        return {w,h,samples:stage.samples,partial};
    }
    await ready();await rpc('zoom',{value:.75});await wait(350);
    await open();await click('quality','quality');await close();
    await set('off');const disabled=coverage();
    check(!disabled.samples&&!disabled.partial,'AA off');
    await set('msaa');const hardware=coverage();
    check(hardware.w===disabled.w&&hardware.h===disabled.h,'MSAA preserves resolution');
    if(hardware.samples>1)check(hardware.partial>100,'MSAA partial coverage');
    const original=stage.renderer;
    await set('super');const supersampled=coverage();
    check(stage.renderer===original,'reused GPU context');
    check(supersampled.w>hardware.w&&supersampled.h>hardware.h,'supersampling');
    check(supersampled.w*supersampled.h<=6800000&&Math.max(supersampled.w,supersampled.h)<=4096,'pixel budget');
    await log({disabled,hardware,supersampled,dpr:devicePixelRatio});
    await click('compare','split');stage.draw();check(!stage.renderer.getContext().getError(),'split');
    await rpc('qaShot',{name:'AA-split'});
    await open();await rpc('qaShot',{name:'AA-settings'});
    await click('quality','lite');check(field().disabled,'lite control');await close();
    const lite=coverage();check(!lite.samples&&!lite.partial,'lite skips AA');
    await open();await click('quality','skeleton');check(field().disabled,'wire control');await close();
    check(stage.wire,'wire');
    await open();await click('quality','quality');check(field().value==='super','remember high mode');await close();
    check(coverage().w===supersampled.w,'restore SSAA');
    await set('auto');await click('play');await wait(850);await click('play');
    check(stage.frame>0&&!S.noGL,'play');
    await rpc('qaSize',{w:Math.round(960*devicePixelRatio),h:Math.round(700*devicePixelRatio)});
    await wait(300);await open();
    const monitor=$('[data-key="cfg.monitor"]');monitor.click();
    check(field().closest('.modal-main').scrollWidth<=field().closest('.modal-main').clientWidth+1,'settings overflow');
    await close();
    const label=$('#preview-budget');
    check(label.parentNode.scrollWidth<=label.parentNode.clientWidth+1,'monitor overflow');
    await click('go','materials');await ready();
    await set('off');check(!coverage().samples,'material mode AA off');
    await set('super');check(stage.static&&stage.superScale>1,'material mode SSAA');
    await log({lite,errors});
    check(!errors.length,'runtime errors');
    await log('passed');
}catch(e){await log('FAIL '+String(e.stack||e));await rpc('qaShot',{name:'error'})}
await rpc('qaExit')
})();'Atelier UI test'
