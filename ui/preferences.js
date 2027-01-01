import {$,$$,esc,ic,ib,btn,note,seg,select,field,toggle,modal,notice,S,output,pick,store} from './common.js';
import * as monet from './monet.js';
import {profile,profileName,profiles,frameCaps} from './performance.js';
import {stage} from './scene.js';

let tab='palette';
const view=()=>$('#modal[open].preferences');
const tabs=[['palette','主题配色','palette'],['performance','预览性能','speed'],['workspace','工作区','tune']];
const swatch=(seed,sel=false,title='点击锁定此颜色')=>`<button type="button" class="paint-dot" style="--chip:${seed}" title="${seed} · ${title}" aria-label="选择 ${seed}" aria-pressed="${sel}" data-act="setSeed" data-v="${seed}"><span></span></button>`;
function preview(){
    return `<div class="color-stage" aria-hidden="true">
        <svg viewBox="0 0 304 150" preserveAspectRatio="xMidYMid slice">
            <rect width="304" height="150" fill="var(--tint)"/>
            <circle cx="226" cy="58" r="42" fill="var(--altTint)"/>
            <circle cx="226" cy="58" r="28" fill="var(--panel)"/>
            <path d="M0 37Q47 33 101 75T200 85T304 54V150H0" fill="var(--sw2)"/>
            <path d="M0 114Q41 105 125 102C196 102 226 46 304 72V150H0" fill="var(--sw3)"/>
            <path d="M0 72C78 72 129 142 231 109L304 94V150H0" fill="var(--primary)"/>
            <path d="M0 149C81 103 165 170 237 129C266 113 278 103 304 102V150H0" fill="var(--accent2)"/>
            <g fill="var(--primary)"><path d="M44 10Q44 32 62 32Q44 32 44 52Q44 32 25 32Q44 32 44 10"/><path d="M68 32Q68 41 77 41Q68 41 68 51Q68 41 59 41Q68 41 68 32"/></g>
            <g fill="var(--accent2)"><circle cx="109" cy="27" r="2.5"/><circle cx="133" cy="50" r="3"/><circle cx="284" cy="29" r="2.6"/></g>
        </svg>
        <div class="color-caption"><span>Monet</span><b>${esc(monet.styles.find(([k])=>k===S.cfg.colorStyle)?.[1])}</b></div>
    </div>`;
}
function choices(act,items,value,kind=''){
    return `<div class="pref-options ${kind}">${items.map(([k,n,icon,hint])=>`<button type="button" data-act="${act}" data-v="${k}" aria-pressed="${k===value}" title="${esc(hint||n)}">${ic(icon,22,k===value)}<span>${esc(n)}</span>${hint?`<small>${esc(hint)}</small>`:''}</button>`).join('')}</div>`;
}
function extracted(){
    const c=S.cfg,{seed,choices:list,label,busy,error}=monet.current();
    const fixed=c.colorSource==='fixed',color=seed.toUpperCase();
    const saved=c.favorites.includes(color);
    const hint={model:'更换目标角色时更新。优先取贴图颜色。',image:'仅保存色板，图片留在本机。',system:'切回工坊时同步 Windows 主题色。',wallpaper:'切回工坊时在本机读取桌面壁纸。',fixed:'已锁定。换角色时保留当前颜色。'}[c.colorSource];
    return `<div class="palette-readout">
        <div class="row min0"><span class="seed" style="background:${color}"></span><div class="grow"><strong>${esc(color)}</strong><small title="${esc(label)}" class="clip">${busy?'正在本机取色…':esc(label)}</small></div>
        ${ib('favorite',saved?'favorite':'favorite_border',saved?'取消收藏':'收藏当前色','',saved?'selected small':'small')}
        ${ib('setSeed',fixed?'lock':'lock_open',fixed?'切回角色自动取色':'锁定当前色',fixed?'model':color,'small')}</div>
        <div class="color-row">${(list.length?list:[color]).map(s=>swatch(s,s===color)).join('')}
        <div class="grow"></div>${c.colorSource==='image'?btn('pickImage','换图片','image','text sm'):['model','wallpaper','system'].includes(c.colorSource)?ib('resample','refresh','重新取色','','small'):''}</div>
        <small class="source-hint ${error?'error-text':''}" role="status">${esc(error||hint)}</small></div>`;
}
function colorSection(){
    const c=S.cfg;
    return `<div class="preference-layout">
      <aside class="preview-column">${preview()}<div id="color-info">${extracted()}</div>
        <div class="hex-input"><label title="自定义主题色"><input type="color" id="custom-color" data-key="customColor" value="${monet.current().seed}" aria-label="自定义主题色"></label>
        <input type="text" id="seed-value" aria-label="十六进制颜色" value="${monet.current().seed}" maxlength="7" spellcheck="false">${ib('useHex','check','应用并锁定颜色','','small primary')}</div>
      </aside>
      <div class="pref-main">
        <section><h3>明暗模式</h3>${seg('prefTheme',c.theme,[['auto','跟随系统','contrast'],['light','浅色','light_mode'],['dark','深色','dark_mode']],'full')}</section>
        <section><div class="between"><h3>取色来源</h3><small>也可拖入本机图片</small></div>${choices('colorSource',monet.sources,c.colorSource)}</section>
        <section><h3>配色风格</h3>${choices('colorStyle',monet.styles,c.colorStyle)}</section>
        <section><div class="between"><h3>常用色</h3><small>选择色块即可锁定</small></div>
        <div class="color-row">${monet.defaults.map(v=>swatch(v,c.colorSource==='fixed'&&v===c.seed)).join('')}</div>
        <div id="saved-colors"></div></section>
        ${toggle('cfg.strongContrast','增强文字和控件对比度',c.strongContrast)}
      </div></div>`;
}
function performanceSection(){
    const c=S.cfg,p=profile(),d=S.device||{};
    const noAA=p==='skeleton'||p==='lite';
    const ram=d.ram?Math.round(d.ram/1024)+' GB 内存':'Windows x64';
    const hint={
        auto:'均衡预览，贴图按数量分配尺寸，先显示模型和动作。',
        lite:'贴图最长边 384 像素，画布最高 1×，减少动画和模糊效果。',
        quality:'贴图最长边 1024 像素，基础像素密度最高 2×，播放时保持清晰度。',
        skeleton:'跳过网格和贴图，用关节检查动作与取景。材质页另用流畅模式。'
    }[p];
    const msg=S.noGL?'WebGL 2 暂不可用，正在使用骨架。可继续编辑和导出。':hint;
    return `<div class="perf-area stack">
      <div class="perf-summary"><div class="perf-symbol">${ic('speed',36)}</div><div class="grow">
      <h3>${c.performance==='auto'?'自动 · ':''}${profileName(p)}预览</h3><p>${esc(msg)}</p></div>
      <div class="device-info"><strong>${esc(ram)}</strong><small>${d.cores||navigator.hardwareConcurrency||'—'} 个逻辑处理器</small></div></div>
      ${choices('quality',profiles,c.performance,'quality-options')}
      <div class="grid2">${select('cfg.frameCap','预览帧率上限',c.frameCap,frameCaps.map(n=>[n,n+' 帧 / 秒']),'60 / 120 帧可预览帧间姿势。实际帧率受屏幕和性能限制，VMD 仍为 30 帧 / 秒。')}
      ${select('cfg.sharp','均衡预览像素密度',c.sharp,[[1,'流畅 · 1×'],[1.5,'均衡 · 1.5×'],[2,'精细 · 2×']],'均衡档下生效，超采样前最高为屏幕像素密度。',p==='auto'?'':'disabled')}</div>
      ${select('cfg.antialias','模型抗锯齿',c.antialias,[['auto','自动'],['msaa','硬件 · MSAA'],['super','高清 · MSAA + 超采样'],['off','关闭']],noAA?'流畅和骨架档自动关闭。切换到均衡或精细档后恢复。':'自动优先用硬件，缺少 MSAA 时尝试超采样。高清档每边最多放大 2 倍，更耗显存。',noAA?'disabled':'')}
      ${toggle('cfg.adaptive','播放时自动调整分辨率',c.adaptive,'均衡和流畅模式下，卡顿时降低负载，暂停后恢复清晰度。',false,['auto','lite'].includes(p)?'':'disabled')}
      ${toggle('cfg.mmdLook','MMD 风格光照',c.mmdLook!==false,'使用 Toon 色阶、描边和 VMD 灯光。流畅档省略描边，关闭可恢复柔光。')+toggle('cfg.selfShadow','角色自阴影',c.selfShadow!==false,'按材质投影，跟随 VMD 自阴影开关。需开启 MMD 风格光照并使用均衡或精细档。')+toggle('cfg.monitor','显示播放帧率',c.monitor,'预览右下角显示实际帧率，暂停时显示画布尺寸。悬停可查看抗锯齿状态。')}
      <div class="perf-note">${ic('verified',20)}<span>所有档位只改变预览。导出都按原始模型、动作和镜头计算。</span></div>
    </div>`;
}
function workspaceSection(){
    const c=S.cfg;
    return `<div class="stack relaxed workspace-prefs">
      ${select('cfg.zoom','界面缩放',c.zoom,[[.75,'75%'],[.85,'85%'],[.9,'90%'],[1,'跟随系统'],[1.1,'110%'],[1.25,'125%'],[1.5,'150%'],[1.75,'175%']],'在 Windows 显示比例基础上调整，适用于高分屏。')}
      ${toggle('cfg.wide','展开侧栏',c.wide,'宽度足够时改用左对齐标签')+toggle('cfg.reduce','减少界面动画',c.reduce,'流畅和骨架模式会自动减少动画。')+toggle('cfg.resume','启动时恢复工作区',c.resume,'草稿自动保存在这台电脑。正式项目建议按 Ctrl + S。')}
      <div><div class="between"><h3>导出文件夹</h3>${btn('selectOut','更改','folder_open','text sm')}</div><p class="path">${esc(output())}</p><small>材质重命名默认写到原 PMX 旁边，可选复制贴图到导出目录。</small></div>
      <div class="row wrap">${btn('help','使用说明','help','ghost')+btn('licenses','开源声明','description','ghost')+btn('resetCfg','恢复偏好','','text')}</div>
    </div>`;
}
function updateChips(){
    if(!view()||tab!=='palette')return;
    const info=$('#color-info');if(!info)return;
    const focused=document.activeElement,seed=$('#seed-value'),old=focused?.closest('#color-info')?focused.dataset.act:null;
    info.innerHTML=extracted();
    if(old)info.querySelector('[data-act="'+old+'"]')?.focus({preventScroll:true});
    if(focused!==seed&&!seed.dataset.dirty)seed.value=monet.current().seed;
    $('#custom-color').value=monet.current().seed;
    const f=S.cfg.favorites;
    $('#saved-colors').innerHTML=f.length?`<div class="color-row favorites">${ic('favorite',18,true)}${f.map(s=>swatch(s,s===monet.current().seed)).join('')}</div>`:'';
}
document.addEventListener('palettechange',updateChips);
export function open(where=tab){
    const d=view(),prev=tab,scroll=d?.querySelector('.modal-main')?.scrollTop||0;
    const focused=d?.contains(document.activeElement)?document.activeElement.dataset:null;
    if(tabs.some(([k])=>k===where))tab=where;
    const page=tab==='performance'?performanceSection:tab==='workspace'?workspaceSection:colorSection;
    modal('外观与设置',page(),`<small class="grow">MMD 工坊 ${esc(S.boot.version)}　·　偏好自动保存</small>`+btn('close','完成','done','primary'),'xwide preferences','tune');
    $('.modal-head',view()).insertAdjacentHTML('afterend',`<div class="pref-nav">${seg('prefTab',tab,tabs,'full')}</div>`);
    if(d&&prev===tab)$('.modal-main',view()).scrollTop=scroll;
    if(focused?.act){
        const next=$$('#modal [data-act]').find(el=>el.dataset.act===focused.act&&el.dataset.v===focused.v);
        next?.focus({preventScroll:true});
    }
    if(tab==='palette'){
        const field=$('#seed-value');
        field.oninput=()=>field.dataset.dirty='1';
        field.onkeydown=e=>{if(e.key==='Enter'){e.preventDefault();$('[data-act=useHex]').click()}};
        updateChips();
    }
}
function set(k,v){S.cfg[k]=v;store('cfg',S.cfg)}
async function image(){
    const [path]=await pick('image','从本机图片获取主题色');
    if(path&&await monet.useImage(path)&&view())open('palette');
}
export async function handle(a,v,refresh){
    switch(a){
        case 'settings':open();break;
        case 'palette':case 'performance':case 'prefTab':open(v||a);break;
        case 'colorStyle':
            set('colorStyle',v);await monet.apply();if(view())open();break;
        case 'prefTheme':
            set('theme',v);refresh();open();break;
        case 'colorSource':
            if(v==='image'&&!S.cfg.imageSeeds.length){await image();break}
            if(v==='fixed')await monet.lock(monet.current().seed);
            else{set('colorSource',v);monet.sync(true)}
            open();break;
        case 'resample':await monet.sync(true);break;
        case 'pickImage':await image();break;
        case 'setSeed':case 'useHex':case 'accent':
            if(v==='model'){set('colorSource','model');await monet.sync(true)}
            else{
                const seed=a==='useHex'?'#'+$('#seed-value').value.trim().replace(/^#/,''):a==='accent'?({violet:'#7456D3',mint:'#008675',berry:'#B24D7F'})[v]:v;
                await monet.lock(seed);
            }
            if(view())open();break;
        case 'favorite':monet.favorite(monet.current().seed);break;
        case 'quality':
            if(S.cfg.performance===v)break;
            set('performance',v);refresh();
            if(S.page==='fit'||S.page==='materials')S.refresh();
            open('performance');break;
        default:return false;
    }
    return true;
}
export async function change(k,v){
    if(k==='customColor'){await monet.lock(v);if(view())open('palette');return true}
    if(k==='cfg.mmdLook'||k==='cfg.selfShadow'){if(stage.actor)stage.draw();return true}
    if(k==='cfg.monitor'){stage.indicate();return true}
    return false;
}

