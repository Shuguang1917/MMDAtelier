import {$,$$,esc,base,ic,ib,btn,pill,note,seg,select,toggle,field,roleNames,roles,modal,close,notice,busy,fail,S,call,native,output,store,load,choose,explore,inputVal,clamp,debounce,rememberResult,delay,failPage,fmt} from './common.js';
import * as monet from './monet.js';
import * as prefs from './preferences.js';
import {setBudget} from './performance.js';
import * as project from './project.js';
import * as fit from './fit.js';
import * as materials from './materials.js';
import * as tools from './tools.js';

const registry={
    fit:['镜头适配','videocam',fit],
    timeline:['时间轴','view_timeline',tools],
    materials:['材质分组','palette',materials],
    textures:['贴图整理','texture',materials],
    mapping:['轨道映射','account_tree',tools],
    beat:['节拍标记','graphic_eq',tools],
    check:['工程体检','fact_check',tools]
};
const active=()=>registry[S.page][2];
let booted=false,batchJob=null;
Object.assign(S,{remember:project.remember,mark:project.mark,models:project.models,assign:project.assign,payload:project.payload,
    assets:project.assetsDialog,projectDialog:project.projectDialog,select:project.selectTarget,go,paint,batch:openBatch,refresh:()=>go(S.page)});
const system=matchMedia('(prefers-color-scheme:dark)');
function theme(){
    const root=document.documentElement;
    const dark=S.cfg.theme==='dark'||S.cfg.theme==='auto'&&system.matches;
    root.dataset.theme=dark?'dark':'light';
    root.dataset.accent='monet';root.dataset.wide=!!S.cfg.wide;setBudget();monet.apply();
    native('theme',{dark}).catch(()=>{});
}
system.onchange=()=>{theme();if(booted)paint()};
function paint(){
    const dark=document.documentElement.dataset.theme==='dark';
    $('#bar').innerHTML=`${ib('menu','menu','展开或收起导航栏','','compact-hide')}
        <button class="brand" data-act="project" title="项目管理"><svg class="brand-mark" width="37" height="37" aria-hidden="true" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">
<defs><linearGradient id="brand-g" gradientUnits="userSpaceOnUse" x1="7" y1="0" x2="60" y2="62"><stop stop-color="var(--sw1,#9579ff)"/><stop offset="1" stop-color="var(--primary)"/></linearGradient></defs>
<path fill="url(#brand-g)" d="M31 2a13 13 0 0 1 10 5l2 3 4-.15a12 12 0 0 1 12 15l-1 4 2 3a13 13 0 0 1-6 19l-4 1-2 4a13 13 0 0 1-18 4l-3-2-5 1a13 13 0 0 1-15-11l-.3-5-3-3a13 13 0 0 1 0-17l3-3 .3-4A13 13 0 0 1 22 5l3 .6Q28 2 31 2"/>
<path fill="var(--tint)" d="M17.7 21a3.5 3.5 0 0 1 5-3l21 11a3.9 3.9 0 0 1 0 7l-21 11a3.5 3.5 0 0 1-5-3z"/>
<path fill="var(--on)" d="M28.2 23.5a3.2 3.2 0 0 1 4.7-2.8l17 9a3.2 3.2 0 0 1 0 5.6l-17 9a3.2 3.2 0 0 1-4.7-2.8z"/>
<circle fill="var(--sw3,#80efda)" cx="48" cy="13.5" r="7.2"/>
</svg>MMD 工坊</button><div class="separator"></div>
        <button class="project" data-act="project" title="项目管理 · Ctrl + O">${ic(S.p.demo?'interests':'folder',19)}<span class="clip">${esc(S.p.name)}</span>${ic('keyboard_arrow_down',19)}</button>
        <div class="grow"></div>
        <div class="row gap4 optional">${ib('undo','undo','撤销 · Ctrl + Z','','',S.undo.length?'':'disabled')}${ib('redo','redo','重做 · Ctrl + Y','','',S.redo.length?'':'disabled')}</div>
        <div class="row gap4">${ib('save','save','保存项目 · Ctrl + S')+ib('history','history','导出记录')+ib('palette','palette','Monet 动态主题','','compact-hide theme-button')+ib('theme',dark?'light_mode':'dark_mode',dark?'切换至浅色':'切换至深色','','compact-hide')+ib('settings','settings','外观与设置','','mobile-settings')}</div>
        <div class="separator"></div>${btn('import','导入素材','add','tonal','导入 PMX、VMD 或 WAV · Ctrl + I')}`;
    const title=S.p.name;
    if(S.lastTitle!==title){native('caption',{name:title}).catch(()=>{});S.lastTitle=title}
    $('#rail').innerHTML=Object.entries(registry).map(([k,[label,icon]])=>`<button class="nav ${k===S.page?'selected':''}" data-act="go" data-v="${k}" aria-current="${k===S.page?'page':'false'}" title="${label}  ·  Alt + ${1+Object.keys(registry).indexOf(k)}"><span>${ic(icon)}</span>${label}</button>`).join('')+
        `<button class="nav nav-bottom" data-act="help" title="使用说明 · F1"><span>${ic('help')}</span>使用说明</button><button class="nav settings-nav" data-act="settings" title="设置"><span>${ic('settings')}</span>设置</button>`;
}
function go(page){
    if(!Object.hasOwn(registry,page))return;
    active().unmount?.();
    const serial=++S.serial;
    S.page=page;setBudget();monet.sync();paint();
    const root=$('#main');
    root.scrollTop=0;root.className=page;
    root.innerHTML='<div class="startup"><div class="progress"></div><p>正在准备工作区…</p></div>';
    Promise.resolve().then(()=>serial===S.serial&&active().mount(page,serial)).catch(e=>{
        if(S.serial===serial)failPage(registry[page][0],e,page==='timeline'||page==='mapping'?'motion':page==='beat'?'audio':'target')
    });
    if(booted)S.mark();
}
const guide=[
    ['镜头适配','在项目素材中加入目标 PMX、镜头 VMD，尽量提供原角色与动作。点参考模型旁的搜索图标，可从动作的 VMD 文件头读取名称，在本机匹配或导入参考。没有原角色时，参考值使用「頭」骨的 Y 坐标，单位为 MMD 坐标。'],
    ['构图与导出','先试智能关键帧。点击构图巡检，定位偏差大的帧，试用逐帧补偿或单独微调该段。书签可保存适配预设。导入 WAV 后可主动开启音乐跟随。选择「对比」查看同一角色前后构图，选「原角色」查看原角色和目标的同帧对照，拖动分割线。逐帧模式可平滑构图补偿，适合长镜头。想减少帧点可在高级模式开启智能精简。高级模式可限定区间和边界过渡。切换至相机模式载入镜头.vmd，角色动作请选中目标模型载入。'],
    ['动作与避碰','动作联动会调整中心和足 IK 等位移。避碰按肩宽估计头、躯干与手臂，修正过的上臂会烘焙为逐帧记录。贴脸、抱臂、衣发和物理碰撞需在 MMD 复查。在「镜头适配 → 高级」可开启 Bullet 2.75 物理预览。效果以 MMD 为准，工坊不加载 MME。'],
    ['时间轴与分镜','支持联动处理动作、镜头与等速 WAV，也能将眨眼、口型等表情合并到已有动作。只裁切原始关键帧，不会在区间边界补帧。选择要保留的轨道，其他轨道从导出副本移除。重叠时可以停止或指定记录。镜像交换日文左右名称并翻转有关坐标。切镜检测是启发式估计。'],
    ['材质分组与贴图','本地词典按原名、英文名和贴图名推断，可多选统一改组。分组作为名称前缀写入，不调整材质绘制顺序。仅重命名的副本与原文件共用贴图。整理贴图可按文件名查找、按内容去重、按最长边缩放并导出独立模型目录。'],
    ['轨道映射与表情','只改已选轨道，不会自动丢弃陌生名称。VMD 使用 CP932 编码，骨骼与表情名不超过 15 字节。生成眨眼或音量口型时，请先确认模型的表情名，并避免与现有表情冲突。'],
    ['节拍与体检','节拍以 30 fps 计算，自动 BPM 需结合首拍和波形校准。无音频可手填。口型依据振幅生成单个表情，不区分音素。工程体检会列举模型与动作匹配、文件引用和时长差，无法代替实际播放。'],
    ['动态主题与预览性能','顶部调色盘会打开 Monet 主题配色。默认从目标模型材质和贴图取色，也可选择自选图片、Windows 主题色、壁纸或固定色。点锁形图标保留当前颜色。预览右下角可选流畅、骨架或精细。骨架预览仅用于取景和动作检查，无法查看衣物、材质与表情。画质设置不改变文件导出。'],
    ['项目与快捷键','Ctrl + I 导入素材，Ctrl + O 打开项目，Ctrl + S 保存，Ctrl + Shift + S 另存，Ctrl + Z / Y 撤销与重做，Alt + 1~7 切换工具，F1 帮助。预览区按空格播放，← → 逐帧查看，按住 Shift 跳 10 帧。']
];
function help(){
    modal('使用说明',`<div class="stack">${note('首次使用建议打开 Lumi 示例。拖入自己的素材后，示例素材会自动退出。导出文件独立保存。','purple','tips_and_updates')}
      ${guide.map(([a,b],i)=>`<details ${i===0||[0,3,4,4,5,6,6][Object.keys(registry).indexOf(S.page)]===i?'open':''}><summary>${esc(a)}</summary><p>${esc(b)}</p></details>`).join('')}</div>`,
        btn('manual','完整图文指南','menu_book','text')+btn('sample','打开示例','toys','tonal')+btn('close','完成','','primary'),'wide','help');
}
function openBatch(tool){
    if(S.p.models.length<2){project.assetsDialog();return}
    batchJob={tool,stop:false};
    const mat=tool==='materials';
    modal(mat?'批量导出材质':'批量适配',`<div class="stack">${note(mat?'使用各模型的材质编辑和统一导出设置。包含筛选隐藏的材质。':'每个目标模型使用当前参考、动作、镜头和参数，分别输出。')}
      <div class="section"><h3>目标模型 · ${S.p.models.length}</h3>${btn('batchToggle','全选 / 清空','','text sm')}</div>
      ${S.p.models.map((f,i)=>`<label class="row" title="${esc(f)}"><input type="checkbox" data-batch="${i}" checked><span class="clip">${esc(base(f))}</span></label>`).join('')}
      <p class="path">${esc(mat&&!S.p.material.bundle?'输出到各 PMX 旁边':output())}</p></div>`,btn('close','取消','','text')+btn('runBatch','开始批量导出','play_arrow','primary'),'wide','layers');
}
async function runBatch(){
    const rows=$$('[data-batch]:checked').map(i=>S.p.models[+i.dataset.batch]);
    if(!rows.length)throw new Error('请至少选择一个目标');
    const mat=batchJob.tool==='materials';
    close();let results=[];
    await busy('正在批量处理',async change=>{
        $('#task .card').insertAdjacentHTML('beforeend',btn('stopBatch','完成当前项后停止','stop','text'));
        for(const file of rows){
            if(batchJob.stop)break;
            change((results.length+1)+' / '+rows.length+' · '+base(file));
            try{
                const r=mat?await materials.exportOne(file):await call('exportFit',{...S.payload(),target:file});
                rememberResult((mat?'批量材质':'批量适配')+' · '+base(file),r);
                results.push([file,r]);
            }catch(e){results.push([file,null,e.message])}
        }
    });
    modal('批量结果',`<div class="stack tight"><h3>完成 ${results.filter(r=>r[1]).length} / ${rows.length} 份</h3>
        ${results.map(([f,r,err])=>r?`<button class="file-line" data-act="explore" data-v="${esc(r.folder)}">${ic('folder_open')}<span class="clip">${esc(base(f))}</span></button>`:note(base(f)+' · '+err,'bad','error')).join('')}
        ${results.length<rows.length?note('已按要求停止，未开始的任务没有写入文件。'):''}</div>`,btn('close','完成','','primary'),'wide','layers');
}
function configRefresh(){
    store('cfg',S.cfg);theme();paint();
}
async function action(a,v,el,e){
    if(S.task){
        if(a==='cancelTask')await native('cancel');
        if(a==='stopBatch'&&batchJob){batchJob.stop=true;el.disabled=true;el.textContent='正在等待当前项完成…'}
        return;
    }
    if(a==='close'){close();return}
    if(a==='go'){close();go(v);return}
    if(a==='menu'){if(innerWidth<1210){document.documentElement.toggleAttribute('data-drawer');return}S.cfg.wide=!S.cfg.wide;configRefresh();return}
    if(await prefs.handle(a,v,configRefresh))return;
    if(a==='help'){help();return}
    if(a==='manual'){await native('manual');return}
    if(a==='theme'){S.cfg.theme=document.documentElement.dataset.theme==='dark'?'light':'dark';configRefresh();return}
    if(a==='selectOut'){const folder=await choose(output(),'选择工坊导出文件夹');if(folder){S.cfg.output=folder;configRefresh();if($('#modal').open)prefs.open('workspace');else go(S.page)}return}
    if(a==='resetCfg'){
        S.cfg={...defaultCfg};monet.migrate({});configRefresh();await native('zoom',{value:1});
        S.refresh();prefs.open('workspace');return
    }
    if(a==='licenses'){await explore(S.boot.base+'\\licences');return}
    if(a==='explore'){await explore(v);return}
    if(a==='batch'){openBatch(v||S.page);return}
    if(a==='runBatch'){await runBatch();return}
    if(a==='batchToggle'){let on=!!$('[data-batch]:not(:checked)');$$('[data-batch]').forEach(i=>i.checked=on);return}
    if(await project.act(a,v))return;
    await active().act?.(a,v,el,e);
}
const defaultCfg={...S.cfg};
function binding(key,v,el,e,commit){
    if(!key)return;
    if(key==='current'&&commit)return project.selectTarget(v);
    if(key==='customColor')return commit?prefs.change(key,v):undefined;
    const [k,prop]=key.split('.');
    if(k==='cfg'&&commit&&Object.hasOwn(S.cfg,prop)){
        S.cfg[prop]=typeof S.cfg[prop]==='number'?+v:v;
        configRefresh();
        if(prop==='zoom')native('zoom',{value:+v}).catch(fail);
        if((prop==='sharp'||prop==='antialias')&&['fit','materials'].includes(S.page))go(S.page);
        if(prop==='mmdLook'||prop==='selfShadow')return prefs.change(key,v);
        if(prop==='monitor')return prefs.change(key,v);
        return;
    }
    if(prop&&Object.hasOwn(S.p,k)&&Object.hasOwn(S.p[k],prop)){
        if(!commit)return active().live?.(key,v,el,e);
        const was=S.p[k][prop];
        if((typeof was==='number'||key==='time.end')&&v!=='')v=Number(v);
        if(el.type==='number'&&(v===''&&key!=='time.end'||el.validity.rangeOverflow||el.validity.rangeUnderflow||el.validity.stepMismatch)){
            el.value=was;notice('请填写有效数值 · '+el.min+' 至 '+el.max,'warn');return;
        }
        if(v===was){active().endLive?.();return}
        S.remember();S.p[k][prop]=v;S.mark();
        return active().change?.(key,v,el,e);
    }
    if(commit)return active().change?.(key,v,el,e);
    return active().live?.(key,v,el,e);
}
function changeEvent(e){
    const el=e.target;
    if(!el.dataset.key||S.task)return;
    const s=el.closest('.slider');
    if(s&&el.value!==''){
        const rg=$('[type=range]',s),n=$('[type=number]',s);
        if(el===rg)n.value=Number(rg.value).toFixed(+rg.dataset.digits);else rg.value=n.value;
        rg.style.setProperty('--progress',(rg.value-rg.min)/(rg.max-rg.min)*100+'%');
    }
    Promise.resolve().then(()=>binding(el.dataset.key,inputVal(e),el,e,e.type==='change')).catch(fail);
}
document.addEventListener('click',e=>{
    const el=e.target.closest('[data-act]');
    if(el&&!el.disabled)action(el.dataset.act,el.dataset.v||'',el,e).catch(fail);
    else if(e.target===$('#modal')&&!S.task){
        const r=e.target.getBoundingClientRect();
        if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)close();
    }
});
document.addEventListener('input',changeEvent);
document.addEventListener('change',changeEvent);
$('#modal').addEventListener('cancel',e=>{e.preventDefault();if(!S.task)close()});
document.addEventListener('keydown',e=>{
    if(!booted||S.task)return;
    if($('#modal').open){if(e.key==='Enter'&&e.target.dataset.key==='projname')action('rename').catch(fail);return}
    const typing=e.target.matches('input:not([type=range]),textarea,select,[contenteditable]');
    const ctrl=e.ctrlKey&&!e.altKey;
    let a=e.key==='F1'?'help':ctrl?({s:e.shiftKey?'saveAs':'save',o:'open',i:'import',z:typing?'':e.shiftKey?'redo':'undo',y:typing?'':'redo'})[e.key.toLowerCase()]:'';
    if(a){
        e.preventDefault();
        if(typing){e.target.blur();queueMicrotask(()=>action(a).catch(fail))}
        else action(a).catch(fail);
        return;
    }
    if(e.altKey&&Object.keys(registry)[+e.key-1]){e.preventDefault();go(Object.keys(registry)[+e.key-1]);return}
    if(!typing)active().key?.(e);
});
let dragging=null;
const dragOff=()=>{if(dragging)dragging.classList.remove('drop-target');dragging=null;$('#drag').hidden=true};
document.addEventListener('dragover',e=>{
    e.preventDefault();
    if(!e.dataTransfer.types.includes('Files')||S.task)return;
    e.dataTransfer.dropEffect='copy';
    const role=e.target.closest('[data-role]');
    if(role!==dragging)dragOff();
    if(role){dragging=role;role.classList.add('drop-target')}else if(!$('#modal').open)$('#drag').hidden=false;
});
document.addEventListener('dragleave',e=>{if(!e.relatedTarget)dragOff()});
document.addEventListener('drop',async e=>{
    e.preventDefault();const role=dragging?.dataset.role;dragOff();
    if(S.task)return;
    try{
        const files=Array.from(e.dataTransfer.files);
        if(!files.length)return;
        const paths=await call('native.drop',{},files);
        if($('#modal.preferences[open] #color-info')&&paths.length===1&&/\.(png|jpe?g|webp|bmp|tga|tiff?|gif|jfif)$/i.test(paths[0])){
            if(await monet.useImage(paths[0])&&$('#modal.preferences[open]'))prefs.open('palette');
            return;
        }
        await project.assign(paths,role);
    }catch(e){fail(e)}
});
window.addEventListener('unhandledrejection',e=>{fail(e.reason);e.preventDefault()});
window.addEventListener('error',e=>{if(e.message)fail(e.message)});
window.addEventListener('pagehide',()=>{if(booted)store('draft',{p:S.p,project:S.project,page:S.page})});
async function init(){
    [S.boot,S.device]=await Promise.all([call('boot'),native('environment').catch(()=>({}))]);
    const preferences=load('cfg',{})||{};
    Object.assign(S.cfg,preferences);
    if(S.device.example)Object.assign(S.cfg,{theme:'light',colorSource:'model',colorStyle:'vivid',
        performance:S.device.ram>8800&&S.device.free>900?'quality':'auto',zoom:1,resume:false});
    monet.migrate(S.device.example?S.cfg:preferences);
    S.history=load('history',[]);S.recent=load('recent',[]);S.rules=load('rules',{});
    theme();await native('zoom',{value:S.cfg.zoom});
    const draft=S.cfg.resume&&load('draft',null),files=await native('inputs');
    try{S.p=draft?.p&&!files.length?project.normalize(draft.p):project.sample()}catch{S.p=project.sample()}
    await project.indexing();booted=true;
    if(files.length){
        try{await project.assign(files)}catch(e){fail(e)}
        if(!S.serial)go('fit');
    }
    else go(draft?.page&&Object.hasOwn(registry,draft.page)?draft.page:'fit');
}
init().catch(e=>{$('#main').innerHTML=`<div class="card pad">${note('启动失败 · '+e.message,'bad','error')}</div>`;fail(e)});

function closeDrawer(){document.documentElement.removeAttribute('data-drawer')}
document.addEventListener('click',e=>{if(!e.target.closest('[data-act="menu"]'))closeDrawer()},true);
document.addEventListener('keydown',e=>{if(e.key==='Escape')closeDrawer()});
window.addEventListener('resize',closeDrawer);
