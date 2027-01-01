export const $=(sel,base=document)=>base.querySelector(sel), $$=(sel,base=document)=>Array.from(base.querySelectorAll(sel));
export const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
export const ic=(s,size='',fill=false)=>s?`<i aria-hidden="true" class="mi${fill?' filled':''}" ${size?'style="font-size:'+size+'px"':''}>${esc(s)}</i>`:'';
export const val=v=>esc(String(v??''));
export const base=p=>p?String(p).split(/[\\/]/).at(-1):'';
export const stem=p=>base(p).replace(/\.[^.]+$/,'');
export const dir=p=>p?String(p).replace(/[/\\][^/\\]*$/,''):'';
export const fmt=n=>Number(n||0).toLocaleString('zh-CN',{maximumFractionDigits:3});
export const sec=(n,dp=2)=>{
    const scale=10**dp,t=Math.round(Math.abs(n)*scale);
    return (n<0?'−':'')+Math.floor(t/(60*scale)).toString().padStart(2,'0')+':'+((t%(60*scale))/scale).toFixed(dp).padStart(dp?3+dp:2,'0');
};
export const size=n=>n>=1048576?fmt((n/1048576).toFixed(1))+' MB':fmt(Math.ceil(n/1024))+' KB';
export const cache=k=>k?'https://preview.example/'+encodeURIComponent(k):'';
export const clamp=(v,l,h)=>Math.max(l,Math.min(h,v));
export const delay=ms=>new Promise(r=>setTimeout(r,ms));
export function debounce(fn,ms){let timer;return (...args)=>{clearTimeout(timer);timer=setTimeout(()=>fn(...args),ms)}}
export function load(key,def){try{return JSON.parse(localStorage.getItem(key))??def}catch{return def}}
export function store(key,v){try{localStorage.setItem(key,JSON.stringify(v));return true}catch(e){return false}}
let id=0;
const jobs=new Map();
const web=window.chrome.webview;
web.addEventListener('message',e=>{
    const {id,data}=e.data,j=jobs.get(id);if(!j)return;
    jobs.delete(id);if(![...jobs.values()].some(j=>j.work))$('#working').hidden=true;
    data.ok?j.resolve(data.result):j.reject(new Error(data.error));
});
export function call(op,args={},files){
    const msg={id:++id,op,args};
    return new Promise((resolve,reject)=>{
        const work=!op.startsWith('native.')&&!['textureChunk','thumbs','sampleColor','flush'].includes(op);
        if(work)$('#working').hidden=false;
        jobs.set(id,{resolve,reject,work});
        try{if(files)web.postMessageWithAdditionalObjects(msg,files);else web.postMessage(msg)}
        catch(e){jobs.delete(msg.id);reject(e)}
    });
}
export const native=(op,args={})=>call('native.'+op,args);
export const pick=(type,title,multi=false,dir='')=>native('open',{type,title,multi,dir});
export const choose=(path,title='选择文件夹')=>native('folder',{path,title});
export const explore=path=>native('explore',{path});
export const meta=k=>S.meta[S.p.paths[k]]?.info;
export const has=k=>Boolean(S.p.paths[k]&&!S.meta[S.p.paths[k]]?.error);
export const S={
    boot:null,page:'fit',p:{},cfg:{theme:'auto',accent:'violet',zoom:1,wide:false,reduce:false,autoSource:false,roots:true,library:'',resume:true,output:'',sharp:1.5,
        performance:'auto',adaptive:true,frameCap:30,antialias:'auto',monitor:false,mmdLook:true,selfShadow:true,
        colorSource:'model',seed:'#7456D3',colorStyle:'tonal',strongContrast:false,
        imageSeeds:[],favorites:[]},
    meta:Object.create(null),focus:null,serial:0,history:[],recent:[],rules:{},project:'',undo:[],redo:[],task:false,
    go:()=>{},refresh:()=>{},mark:()=>{},remember:()=>{},paint:()=>{},payload:()=>{},models:()=>'',select:()=>{},assign:()=>{},batch:()=>{},assets:()=>{},projectDialog:()=>{},resetSample:()=>{},
};
export const output=()=>S.cfg.output||S.boot.out;
export const roles={
    target:['目标模型','view_in_ar','pmx','选一个角色 PMX'],
    source:['参考模型','person_search','pmx','可选 · 原角色 PMX'],
    motion:['角色动作','directions_run','vmd','可选 · 动作 VMD'],
    camera:['相机镜头','videocam','vmd','镜头 VMD'],
    audio:['音乐','graphic_eq','wav','添加 PCM WAV']
};
export const roleNames=Object.keys(roles);
export function btn(action,label,icon='',cls='tonal',title='',v='',extra=''){
    return `<button type="button" class="btn ${cls}" data-act="${esc(action)}" data-v="${val(v)}" ${title?'title="'+esc(title)+'"':''} ${extra}>${ic(icon,19)}${esc(label)}</button>`;
}
export function ib(action,icon,title,v='',cls='',extra=''){
    return `<button type="button" class="icon ${cls}" data-act="${esc(action)}" data-v="${val(v)}" title="${esc(title)}" aria-label="${esc(title)}" ${extra}>${ic(icon)}</button>`;
}
export const pill=(text,variant='',icon='')=>`<span class="pill ${variant}">${ic(icon,15)}${esc(text)}</span>`;
export const note=(text,variant='',icon='info')=>`<div class="note ${variant}">${ic(icon,18)}<span>${esc(text)}</span></div>`;
export const section=(label,icon='',right='')=>`<div class="section"><h3>${ic(icon,21)}${esc(label)}</h3>${right}</div>`;
export const heading=(title,subtitle='',actions='')=>`<div class="heading"><div class="min0"><h1>${esc(title)}</h1>${subtitle?`<span class="subtitle">${esc(subtitle)}</span>`:''}</div><div class="row wrap">${actions}</div></div>`;
export const empty=(icon,title,detail='',actions='')=>`<div class="empty"><div class="empty-icon">${ic(icon,36)}</div><h2>${esc(title)}</h2><p>${esc(detail)}</p><div class="row wrap">${actions}</div></div>`;
export function field(k,label,x,attrs='',kind='text',hint=''){
    return `<label class="field"><span>${esc(label)}</span><input type="${kind}" data-key="${esc(k)}" value="${val(x)}" ${attrs}>${hint?'<small>'+esc(hint)+'</small>':''}</label>`;
}
export function num(k,label,x,lo=0,hi=9999999,step=1,hint='',attrs=''){
    return field(k,label,x,`min="${lo}" max="${hi}" step="${step}" ${attrs}`,'number',hint);
}
export function opts(choices,current){
    return choices.map(x=>{
        const [value,label,disabled]=Array.isArray(x)?x:[x,x];
        return `<option value="${val(value)}" ${String(current)===String(value)?'selected':''} ${disabled?'disabled':''}>${esc(label)}</option>`;
    }).join('');
}
export function select(k,label,value,choices,hint='',extra=''){
    return `<label class="field">${label?'<span>'+esc(label)+'</span>':''}<div class="select"><select data-key="${esc(k)}" ${extra}>${opts(choices,value)}</select>${ic('expand_more',20)}</div>${hint?'<small>'+esc(hint)+'</small>':''}</label>`;
}
export function toggle(k,label,v,hint='',check=false,attrs=''){
    return `<label class="switch ${check?'check':''}"><input type="checkbox" data-key="${esc(k)}" ${v?'checked':''} ${attrs}><b></b><div>${esc(label)}${hint?'<small>'+esc(hint)+'</small>':''}</div></label>`;
}
export function slider(k,label,x,lo,hi,step,unit='',digits=2){
    return `<div class="slider" data-slider="${esc(k)}"><div class="between"><label for="rg-${esc(k)}">${esc(label)}</label><div class="readout"><input type="number" aria-label="${esc(label)}数值" value="${val(Number(x).toFixed(digits))}" data-key="${esc(k)}" min="${lo}" max="${hi}" step="${step}">${esc(unit)}</div></div><input type="range" id="rg-${esc(k)}" data-key="${esc(k)}" min="${lo}" max="${hi}" step="${step}" value="${val(x)}" data-digits="${digits}" style="--progress:${clamp(100*(x-lo)/(hi-lo),0,100)}%"></div>`;
}
export function seg(action,value,choices,cls=''){
    return `<div class="seg ${cls}">${choices.map(([v,label,icon,title])=>`<button type="button" data-act="${esc(action)}" data-v="${val(v)}" aria-pressed="${String(value)===String(v)}" ${title?'title="'+esc(title)+'"':''}>${ic(icon,18)}${esc(label)}</button>`).join('')}</div>`;
}
export function inputVal(e){
    const t=e.target;
    if(t.type==='checkbox')return t.checked;
    if(t.type==='number'||t.type==='range')return t.value===''?'':Number(t.value);
    return t.value;
}
export function asset(k,compact=false){
    const [label,icon,,placeholder]=roles[k],p=S.p.paths[k],f=S.meta[p],info=f?.info;
    const hint=f?.error|| (info?(f.ext==='.pmx'?info.name+'  ·  '+fmt(info.bones)+' 根骨骼':f.ext==='.vmd'?info.name+'  ·  末帧 '+fmt(info.end):sec(info.seconds)+'  ·  '+info.rate+' Hz'):placeholder);
    return `<div class="asset ${k} ${f?.error?'bad':''} ${compact?'mini':''}" data-role="${k}">
      <button class="asset-pick" data-act="pick" data-v="${k}" title="${esc((p||placeholder)+'\n'+hint)}">
      <div class="asset-symbol">${ic(icon,21)}</div><div class="min0"><small>${label}${f?.error?' · 已失效':''}</small><strong class="clip ${!p?'weak':''}">${esc(base(p)||placeholder)}</strong>${compact?'':`<small class="clip">${esc(hint)}</small>`}</div></button>
      ${k==='source'?ib('match','manage_search','识别原角色、查找或下载','','small'):''}${p?ib('remove','close','移除'+label,k,'small clear'):ib('pick','add','添加'+label,k,'small clear')}</div>`;
}
export function notice(text,kind='',action,callback,ms=3800){
    const el=document.createElement('div');el.className='toast '+kind;el.setAttribute('role','status');
    el.innerHTML=ic(kind==='bad'?'error':kind==='warn'?'warning':'check_circle',21)+'<span>'+esc(text)+'</span>'+(action?'<button type="button">'+esc(action)+'</button>':'')+'<button type="button" aria-label="关闭">'+ic('close',18)+'</button>';
    $('#toasts').appendChild(el);
    if(action)$('button',el).onclick=()=>{el.remove();Promise.resolve().then(callback).catch(fail)};
    el.lastElementChild.onclick=()=>el.remove();
    setTimeout(()=>el.remove(),ms);
}
export function fail(err){
    if(!err||err.name==='AbortError')return;
    const text=String(err.message||err);
    if($('#modal').open){$('#modal-error').innerHTML=note(text,'bad','error');return}
    notice(text,'bad',null,null,8500);
}
export function modal(title,body,actions='',cls='',icon=''){
    const d=$('#modal');
    d.className=cls;
    d.innerHTML=`<div class="modal-head"><h2>${ic(icon)}${esc(title)}</h2>${ib('close','close','关闭')}</div><div class="modal-main">${body}</div><div id="modal-error"></div>${actions?'<div class="modal-foot">'+actions+'</div>':''}`;
    if(!d.open)d.showModal();
    $('.modal-main',d).scrollTop=0;
}
export const close=()=>{const d=$('#modal');d.close();d.innerHTML=''};
export async function busy(title,fn,cancel=false){
    if(S.task)throw new Error('请等待当前任务结束');
    S.task=true;
    const el=$('#task');el.hidden=false;
    el.innerHTML=`<div class="card"><div class="row">${ic('hourglass_top',24)}<h3 id="task-label">${esc(title)}</h3></div><div class="progress"></div><p id="task-caption">正在本机处理…</p>${cancel?btn('cancelTask','取消','close','text'):''}</div>`;
    const root=$('#shell');root.inert=true;
    if($('#modal').open)$('#modal').inert=true;
    try{return await fn((txt)=>$('#task-caption').textContent=txt)}
    finally{S.task=false;el.hidden=true;root.inert=false;$('#modal').inert=false}
}
export function rememberResult(title,r){
    if(!r?.folder)return;
    S.history.unshift({title,when:Date.now(),folder:r.folder,files:r.files||[]});
    S.history=S.history.slice(0,80);store('history',S.history);
}
export function completed(title,r,extra=''){
    rememberResult(title,r);
    if(!r?.folder)return;
    const names=(r.files||[]).map(f=>`<div class="line">${ic(f.toLowerCase().endsWith('.vmd')?'movie':'description',18)}<span class="clip">${esc(f)}</span></div>`).join('');
    modal(title,`<div class="success-block">${ic('check_circle',28,true)}<div><strong>已生成 ${r.files?.length||0} 个文件</strong><p class="path">${esc(r.folder)}</p></div></div>${names}${extra}`,
        btn('close','完成','','text')+btn('explore','打开文件夹','folder_open','primary','',r.folder),'result','task_alt');
}
export async function runExport(op,args,title,detail=()=>'',loading='正在导出并回读检查'){
    const r=await busy(loading,()=>call(op,{...args,out:output()}));
    completed(title,r,detail(r));return r;
}
export function failPage(title,e,role='target'){
    $('#main').innerHTML=heading(title)+`<div class="card page-empty">${empty('report_problem','暂时无法读取',e.message,btn('pick','选择'+roles[role][0],'add','primary','',role)+btn('assets','检查项目素材','folder'))}</div>`;
}
