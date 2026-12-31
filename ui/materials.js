import {$,$$,esc,ic,ib,btn,pill,section,heading,empty,asset,field,select,toggle,seg,opts,note,modal,close,notice,fail,S,call,output,meta,has,fmt,base,size,cache,choose,pick,busy,runExport,completed,store,debounce,clamp} from './common.js';
import {stage} from './scene.js';
import {renderOptions} from './performance.js';

let id=0,source=null,rows=[],names=[],previews={},selected=new Set(),focus=0,previous=0;
let term='',filter='all',solo=false,tab='edit',subset=[],tex=null,inflight=0,rangeStart=0;
const active=()=>id===S.serial;
const key=()=>S.p.paths.target;
const guess=r=>r.why==='贴图推测'||r.why==='待确认';
const rgba=c=>`rgba(${c.slice(0,3).join(',')},${(c[3]??255)/255})`;
const groupTone=x=>({配饰:'purple',身体:'good',眼部:'blue',服装:'blue',鞋袜:'',面部:'good',头发:'purple',其他:'warn'})[x]||'';
function edited(src){
    const changes=S.p.edits[src.sha]||{};
    return src.rows.map(r=>changes[r.i]?{...r,...changes[r.i],why:'手动'}:{...r});
}
function computeNames(){
    const used=new Set();
    names=rows.map(r=>{
        const stem=(S.p.material.tag?'【'+r.group.trim()+'】':'')+r.cn.trim();
        let n=stem,k=1;
        while(used.has(n.toLowerCase()))n=stem+'_'+String(++k).padStart(2,'0');
        used.add(n.toLowerCase());return S.p.material.prefix.trim()+n;
    });
}
function importBar(){
    return S.models()+btn('addModels','添加模型','add','outline');
}
export async function mount(page,serial){
    id=serial;source=tex=null;previews={};rows=[];filter='all';term='';rangeStart=0;focus=0;selected.clear();solo=false;
    const mat=page==='materials',title=mat?'材质分组':'贴图整理';
    if(!key()){
        $('#main').innerHTML=heading(title,'',importBar())+`<div class="card page-empty">${empty(mat?'palette':'texture','选择要处理的模型','支持 PMX 2.0 和 2.1，源文件不会被替换。',btn('addModels','添加 PMX','add','primary')+btn('sample','示例工程','toys','ghost'))}</div>`;
        return;
    }
    if(!mat)return loadTextures();
    const data=await call('materials',{path:key(),rules:S.rules});if(!active())return;
    source=data;rows=edited(source);computeNames();
    $('#main').innerHTML=heading(title,fmt(rows.length)+' 个材质',importBar()+btn('batch','批量导出','layers','tonal','','materials'))+
     `<div class="split"><section class="card data-panel">
      <div class="data-head"><div class="row"><div class="search grow">${ic('search',20)}<input aria-label="筛选材质" id="filter" data-key="query" placeholder="搜索材质、分组或贴图"></div>
      ${ib('dictionary','book_2','个人词典与 CSV 导入','','tonal')+ib('distinct','rule','检查名称与贴图','','')+ib('editReset','restart_alt','还原当前模型的手动修改')}</div>
      <div class="chips" id="groups"></div></div>
      <div class="between selection-bar" id="mat-selection"></div>
      <div class="data-scroll" id="materials-table"></div>
      <div id="mat-foot" class="data-foot"></div></section>
      <aside class="card panel"><div class="panel-head"><h2>材质预览</h2><div class="row gap4">${ib('resetView','center_focus_strong','重置视角','','small')+ib('solo','visibility','仅看选中材质','','small')}</div></div>
      <div class="panel-body stack">
        <div id="model-inspect" class="mini-scene"><div class="spinner"></div><div class="preview-tip">拖动旋转 · 点击拾取</div></div>
        <div id="mat-info"></div>
        <hr><div class="stack tight">${section('导出设置')+toggle('material.tag','组名写入材质名',S.p.material.tag,'按原顺序输出，重名自动编号。')+
          field('material.prefix','额外名称前缀',S.p.material.prefix,'maxlength="32" placeholder="可留空"')+
          toggle('material.bundle','一起复制贴图',S.p.material.bundle,'打包到独立文件夹，更新贴图路径。')}</div>
        <div id="dest-hint"></div>
      </div><div class="panel-foot">${btn('csvMaterial','CSV','table_view','ghost','只导出材质对照表')+btn('writeMaterial','导出模型','file_export','primary large')}</div></aside>
     </div>`;
    drawGroups();drawTable();drawInfo();destination();
    loadViewer().then(()=>{if(serial===S.serial)loadThumbs(rows.map(r=>r.tid).filter(i=>!previews[i]))});
}
function destination(){
    if($('#dest-hint'))$('#dest-hint').innerHTML=note(S.p.material.bundle||S.p.demo?'复制 PMX 与贴图到 '+output():'副本写入原模型旁边并共享贴图。外部脚本若依赖原材质名，需同步调整。');
}
function drawGroups(){
    const groups=[...new Set(rows.map(r=>r.group))],all=[['all','全部',rows.length],['review','待确认',rows.filter(guess).length],['changed','已修改',rows.filter(r=>r.why==='手动').length],
        ...groups.map(g=>['group-'+g,g,rows.filter(r=>r.group===g).length])];
    if(!all.some(([k])=>k===filter))filter='all';
    const track=$('#groups'),before=track.scrollLeft;
    track.innerHTML=all.map(([id,label,count])=>`<button class="chip" data-act="filterMat" data-v="${esc(id)}" aria-pressed="${filter===id}">${esc(label)}<span>${count}</span></button>`).join('');
    track.scrollLeft=before;
    track.onwheel=e=>{if(track.scrollWidth>track.offsetWidth&&e.deltaY){e.preventDefault();track.scrollLeft+=e.deltaY}};
}
function drawSelection(){
    const all=subset.length&&subset.every(i=>selected.has(i));
    $('#mat-selection').innerHTML=`<div class="row"><label class="row"><input type="checkbox" id="select-all" aria-label="全选筛选结果" data-key="allRows" ${all?'checked':''}><span>${selected.size?'已选 '+selected.size+' 项':'全选当前结果'}</span></label>${selected.size?btn('clearSelect','取消选择','','text sm'):''}</div>
      <div class="row gap4">${btn('bulk','批量编辑','edit','tonal sm','勾选后可批量改组或替换部分名称','',selected.size?'':'disabled')}</div>`;
    $('#select-all').indeterminate=!all&&subset.some(i=>selected.has(i));
    $('#mat-foot').innerHTML=`<span class="clip">${esc(base(key()))}</span><span>显示 ${subset.length} / ${rows.length} · 导出含隐藏行</span>`;
}
function thumb(i,color,extra=''){
    const url=previews[i];
    return `<div class="thumb ${extra}" data-thumb="${i}" ${color?'style="--diffuse:'+rgba(color)+'"':''}>${url?`<img loading="lazy" src="${cache(url)}" alt="">`:color?'<b></b>':ic('image',22)}</div>`;
}
function drawTable(reset=false){
    const term2=term.toLocaleLowerCase().trim();
    subset=rows.filter(r=>(filter==='all'||filter==='review'&&guess(r)||filter==='changed'&&r.why==='手动'||filter==='group-'+r.group)&&
        (!term2||[r.orig,r.en,r.tex,r.group,r.cn,r.why,names[r.i]].some(x=>x.toLocaleLowerCase().includes(term2)))).map(r=>r.i);
    const host=$('#materials-table'),y=host.scrollTop;
    const ids=subset.slice(rangeStart,rangeStart+250);
    host.innerHTML=ids.length?`<table class="data-table material-table">
      <colgroup><col style="width:40px"><col style="width:42px"><col><col style="width:20%"><col style="width:32%"><col style="width:43px"></colgroup>
      <thead><tr><th></th><th>#</th><th>原始材质</th><th>组别</th><th>导出名称</th><th></th></tr></thead>
      <tbody>${ids.map(i=>{
        const r=rows[i];return `<tr class="mat-row ${i===focus?'focus-row':''}" data-index="${i}">
          <td><input type="checkbox" data-key="choice" data-id="${i}" ${selected.has(i)?'checked':''} aria-label="选中材质 ${i}"></td>
          <td class="num subtle">${i}</td>
          <td title="${esc([r.orig,r.en,r.tex].join('\n'))}"><div class="row">${thumb(r.tid,r.color)}<div class="min0"><strong class="clip">${esc(r.orig||'未命名')}</strong><small class="clip">${esc(r.tex?base(r.tex):r.en||fmt(r.faces)+' 面')}</small></div></div></td>
          <td>${pill(r.group,groupTone(r.group))}</td>
          <td title="${esc(names[i]+' · '+r.why)}"><span class="clip">${esc(names[i])}</span>${r.missing||guess(r)||r.why==='手动'?`<small class="${r.missing||guess(r)?'warning-text':'tcolor'}">${r.missing?'贴图待查':esc(r.why)}</small>`:''}</td>
          <td>${ib('editRow','edit','编辑材质',i,'small')}</td></tr>`;
      }).join('')}</tbody></table>${pagination(subset.length)}`:empty('search_off','没有符合条件的材质','尝试其他名称或分组。',btn('resetFilter','重置筛选','','tonal sm'));
    host.scrollTop=reset?0:y;
    $$('tr.mat-row',host).forEach(tr=>{
        tr.onclick=e=>{
            if(e.target.closest('button'))return;
            const i=+tr.dataset.index;
            if(e.shiftKey||e.ctrlKey){
                if(e.shiftKey){
                    const a=Math.max(0,subset.indexOf(previous)),b=subset.indexOf(i);
                    for(let id of subset.slice(Math.min(a,b),Math.max(a,b)+1))selected.add(id);
                }else selected.has(i)?selected.delete(i):selected.add(i);
                if(e.target.matches('input'))e.preventDefault();
                previous=i;drawTable();return;
            }
            if(!e.target.matches('input'))setFocus(i);
        };
        tr.ondblclick=e=>{if(!e.target.closest('button,input'))editOne(+tr.dataset.index)};
    });
    drawSelection();
}
function pagination(n){
    return n<=250?'':`<div class="page-step">${btn('pageBack','上一页','','ghost sm','','',!rangeStart?'disabled':'')}<small>${rangeStart+1} – ${Math.min(n,rangeStart+250)} / ${n}</small>${btn('pageNext','下一页','','ghost sm','','',rangeStart+250>=n?'disabled':'')}</div>`;
}
function setFocus(i,scroll=false){
    if(i<0||!rows[i])return;
    focus=i;
    if(scroll&&!subset.includes(i)){filter='all';term='';$('#filter').value='';drawGroups();drawTable()}
    if(scroll&&(subset.indexOf(i)<rangeStart||subset.indexOf(i)>=rangeStart+250)){rangeStart=Math.floor(subset.indexOf(i)/250)*250;drawTable()}
    $$('tr.mat-row').forEach(t=>t.classList.toggle('focus-row',+t.dataset.index===i));
    if(scroll)$('#materials-table .focus-row')?.scrollIntoView({block:'center'});
    drawInfo();
}
function drawInfo(){
    const r=rows[focus],el=$('#mat-info');if(!r||!el)return;
    el.innerHTML=`<div class="between"><div class="row min0">${thumb(r.tid,r.color,'info-thumb')}<div class="min0"><strong class="clip" title="${esc(names[r.i])}">${esc(names[r.i])}</strong><small>${fmt(r.faces)} 面 · ${esc(r.why)}</small></div></div>${ib('editRow','edit','编辑当前材质',r.i,'tonal small')}</div>
    ${r.tex?`<small class="clip mat-path" title="${esc(r.tex)}">${esc(r.tex)}</small>`:''}`;
    if(stage.actor&&stage.target===$('#model-inspect')){stage.actor.highlight(focus,solo);stage.draw()}
}
async function loadViewer(){
    const n=id;
    const host=$('#model-inspect');
    try{
        if(S.noGL)throw new Error('此设备缺少 WebGL 2，可继续使用材质表和缩略图。');
        const options=renderOptions(true);
        const model=await call('mesh',{target:key(),...options});
        if(n!==S.serial)return;
        stage.pixel=S.cfg.sharp;stage.static=true;stage.frame=0;stage.compare='after';stage.noShadow=false;stage.reset();stage.mount(host,true,options.quality);
        if(!await stage.load({model})||n!==S.serial)return;
        $('.spinner',host)?.remove();drawInfo();
        host.onpointerdown=e=>{
            host.setPointerCapture(e.pointerId);let x=e.clientX,y=e.clientY,move=0;
            host.onpointermove=f=>{
                const dx=f.clientX-x,dy=f.clientY-y;move+=Math.abs(dx)+Math.abs(dy);
                if(move>2)stage.drag(dx,dy);x=f.clientX;y=f.clientY;
            };
            host.onpointerup=f=>{host.onpointermove=null;if(move<4)setFocus(stage.pick(f),true)};
            host.onlostpointercapture=()=>{host.onpointermove=null;host.onpointerup=null};
        };
        host.onwheel=e=>{e.preventDefault();stage.wheel(e.deltaY,e.shiftKey)};
        host.ondblclick=()=>{stage.reset();stage.draw()};
        const a=stage.actor;
        for(const m of a.data.mats)if(a.textures.has(m.tex))drawThumb(m.tid,m.tex);
        await a.ready;
    }catch(e){
        if(n===S.serial)host.innerHTML=note('3D 预览受限 · '+e.message);
    }
}
function drawThumb(tid,name){
    if(!name||previews[tid]===name)return;
    previews[tid]=name;
    for(const el of $$('[data-thumb="'+Number(tid)+'"]'))el.innerHTML=`<img loading="lazy" decoding="async" src="${cache(name)}" alt="">`;
}
document.addEventListener('mapready',({detail:{path,tid,name}})=>{
    if(active()&&S.page==='materials'&&path===key())drawThumb(tid,name);
});
async function loadThumbs(ids){
    const n=id,keys=[...new Set(ids.filter(i=>i>=0))];
    try{
        for(let j=0;j<keys.length;j+=4){
            if(n!==S.serial)return;
            const r=await call('thumbs',{path:key(),ids:keys.slice(j,j+4)});
            if(n!==S.serial)return;
            for(const [tid,name] of Object.entries(r))drawThumb(tid,name);
        }
    }catch(e){if(n===S.serial)notice('部分缩略图读取失败 · '+e.message,'warn')}
}
function groupInput(value=''){
    return field('groupName','分组名称',value,'maxlength="40" list="group-names" placeholder="选择已有分组或自定义"')+`<datalist id="group-names">${opts([...new Set([...source.groups,...rows.map(t=>t.group)])])}</datalist>`;
}
function editOne(i){
    const r=rows[i];setFocus(i);
    modal('编辑材质 #'+i,`<div class="stack">
        <div class="row">${thumb(r.tid,r.color,'info-thumb')}<div class="min0"><strong class="clip">${esc(r.orig)}</strong><small class="path">${esc(r.tex||r.en||'纯色材质')}</small></div></div>
        ${groupInput(r.group)+field('newName','翻译名称',r.cn,'maxlength="256"')}
        ${r.orig?toggle('keepRule','同时记入个人词典',false,'以后遇到同名材质时优先采用。'):''}</div>`,
        btn('revertRow','还原','','text','',i)+btn('close','取消','','text')+btn('confirmRow','应用','check','primary','',i),'','edit');
}
const entered=k=>$('[data-key="'+k+'"]')?.value.trim()||'';
function applyEdits(changes){
    for(const [i,val] of Object.entries(changes)){
        if(val&&(!val.group||!val.cn||/[【】\r\n]/.test(val.group)||val.group.length>40||val.cn.length>256))throw new Error('请填写分组与名称，组名不可含【】且不超过 40 字');
    }
    S.remember();const map=S.p.edits[source.sha]??={};
    for(const [i,v] of Object.entries(changes))if(v)map[i]=v;else delete map[i];
    rows=edited(source);computeNames();S.mark();
    drawGroups();rangeStart=0;drawTable();drawInfo();close();
}
function bulk(){
    modal('批量修改 '+selected.size+' 个材质',`<div class="stack">
        ${groupInput()}<div class="grid2">${field('findText','查找名称片段','','maxlength="256"')+field('replaceText','替换为','','maxlength="256"')}</div>
        <div class="grid2">${field('prefixText','在前面添加','','maxlength="80"')+field('suffixText','在末尾添加','','maxlength="80"')}</div>
        ${note('分组留空时保留原分组。查找按普通文字匹配，留空时不替换。修改只影响已勾选的材质。')}</div>`,
        btn('close','取消','','text')+btn('applyBulk','应用到所选','','primary'),'wide','edit');
}
function dictionary(){
    const entries=Object.entries(S.rules);
    modal('个人词典',`<div class="stack">${note('从工坊导出的 UTF-8 CSV 导入。以原始材质名查找，保存在本机，不影响内置词典。','purple','book_2')}
        <div class="between"><h3>${entries.length} 条规则</h3>${btn('importRules','导入 CSV','upload','tonal sm')}</div>
        <div class="rules-list">${entries.slice(0,400).map(([k,v])=>`<div class="row"><div class="grow min0"><span class="clip">${esc(k)}</span><small class="clip">【${esc(v.group)}】${esc(v.cn)}</small></div>${ib('removeRule','delete','移除此条规则',k,'small')}</div>`).join('')}</div>
        ${entries.length>400?note('这里只显示前 400 条'):''}</div>`,btn('close','关闭','','text')+btn('useRules','刷新词典结果','refresh','primary'),'wide','book_2');
}
async function validateExport(item){
    const arr=edited(item),args={...S.p.material,path:item.path,sha:item.sha,rows:arr,out:output()};
    return args;
}
export async function exportOne(file,csvOnly=false){
    const item=source&&source.path===file&&active()?source:await call('materials',{path:file,rules:S.rules});
    if(S.meta[file]?.info?.sha&&item.sha!==S.meta[file].info.sha)throw new Error('模型已变更，请重新导入');
    const args=await validateExport(item);
    return call('exportMaterial',{...args,csvOnly});
}
async function write(csvOnly){
    const r=await busy('检查材质并导出副本',()=>exportOne(key(),csvOnly));
    completed(csvOnly?'材质表已导出':'材质副本已生成',r,csvOnly?'':note(S.p.material.bundle||S.p.demo?'模型与贴图已保存到同一个导出目录。':'输出副本与原 PMX 共用贴图，请勿只移动新模型。','purple'));
}


const labels={outside:'目录外',missing:'缺失',large:'过大',unknown:'解码未知',ok:'正常'};
const problem=r=>['missing','outside','large'].includes(r.status);
const texArgs=()=>({...S.p.tex,path:key(),sha:tex?.sha,out:output()});
async function loadTextures(){
    const n=id,token=++inflight;
    const response=await call('textures',texArgs());
    if(n!==S.serial||token!==inflight)return;
    tex=response;
    const f=tex.rows,a=S.p.tex,missing=f.filter(r=>r.used&&problem(r)).length,fix=f.filter(r=>r.repair).length;
    $('#main').innerHTML=heading('贴图整理',fmt(f.length)+' 个路径 · '+size(f.reduce((n,r)=>n+r.size,0)),importBar()+ib('rescan','refresh','重新扫描'))+
    `<div class="split"><div class="card data-panel">
     <div class="data-head"><div class="row"><div class="search grow">${ic('search',20)}<input aria-label="搜索贴图路径" id="filter" data-key="query" placeholder="搜索贴图文件名或路径" value="${esc(term)}"></div>${btn('scanFolder','查找缺图','manage_search','tonal')}</div>
        <div id="tex-chips" class="chips"></div></div>
     <div class="data-scroll" id="tex-grid"></div>
     <div class="data-foot"><span class="clip">${esc(base(key()))}</span><span>${fmt(f.filter(r=>r.used).length)} 个引用 · ${fmt(f.filter(r=>r.duplicate!=null).length)} 个重复</span></div></div>
     <aside class="card panel"><div class="panel-head"><h2>整理设置</h2>${pill(missing?'待修复 '+missing:'引用完整',missing?'warn':'good',missing?'warning':'check_circle')}</div>
     <div class="panel-body stack">
        <div class="stack tight"><div class="between"><strong>缺图查找目录</strong><div class="row gap4">${ib('scanFolder','folder_open','指定查找目录','','small')+(a.search?ib('unsetFolder','close','清空查找目录','','small'):'')}</div></div>
        <p class="path">${esc(a.search||'未指定')}</p>
        ${note(fix?'有 '+fix+' 个唯一同名文件将写入新模型。请核对查找结果。':'在指定目录及子目录内查找同名文件。只有唯一匹配时才会自动替换。',fix?'good':'','manage_search')}</div>
        ${tex.invalid.length?note('存在 '+tex.invalid.length+' 个越界材质索引，需先修复模型。','bad','error'):''}
        <hr>${toggle('tex.hash','检查重复内容',a.hash,'按 SHA-256 比较内容，关闭可加快列表扫描。')}
        ${toggle('tex.dedup','合并重复文件',a.dedup,'相同内容与扩展名仅复制一份。')}
        ${toggle('tex.skipUnused','跳过未使用贴图',a.skipUnused,'保留原贴图索引和材质顺序。')}
        ${select('tex.edge','贴图最长边',a.edge,[[0,'原尺寸 · 不转码'],[4096,'4096 px'],[2048,'2048 px'],[1024,'1024 px'],[512,'512 px']],'仅下采样普通图片并另存 PNG。球面贴图和特殊格式保留原文件。')}
        ${note('新目录包含 PMX、材质引用的贴图与清单。外部 MME 文件和模型附属说明不在复制范围内。','purple','inventory_2')}
     </div><div class="panel-foot">${btn('texCSV','清单','table_view','ghost')+btn('writeTex','导出整理包','inventory_2','primary large')}</div></aside></div>`;
    drawTextures();loadThumbs(f.map(r=>r.i));
}
function drawTextures(){
    const f=tex.rows;
    const groups=[['all','全部',r=>true],['missing','需检查',r=>r.status!=='ok'],['fix','已匹配',r=>!!r.repair],['dup','重复',r=>r.duplicate!=null],['unused','未使用',r=>!r.used]];
    const strip=$('#tex-chips');
    strip.innerHTML=groups.map(([k,l,fn])=>`<button class="chip" data-act="texFilter" data-v="${k}" aria-pressed="${k===filter}">${l}<span>${f.filter(fn).length}</span></button>`).join('');
    strip.onwheel=e=>{if(strip.scrollWidth>strip.offsetWidth&&e.deltaY){e.preventDefault();strip.scrollLeft+=e.deltaY}};
    subset=f.filter(groups.find(r=>r[0]===filter)?.[2]||(()=>true)).filter(r=>r.path.toLowerCase().includes(term.trim().toLowerCase()));
    const host=$('#tex-grid');host.scrollTop=0;
    host.innerHTML=subset.length?`<div class="texture-grid">${subset.slice(rangeStart,rangeStart+250).map(r=>{
        const status=texturePill(r);
        return `<button class="texture" data-act="texDetails" data-v="${r.i}" title="${esc(r.path)}">${thumb(r.i,null,'tex-thumb')}
         <div class="texture-caption"><strong class="clip">${esc(base(r.path)||'空引用')}</strong><small class="clip">${r.width?r.width+' × '+r.height+' · ':''}${size(r.size)}</small></div>
         <div class="texture-status">${status}</div></button>`;
    }).join('')}</div>${pagination(subset.length)}`:empty('image_not_supported',f.length?'没有符合条件的贴图':'没有外部贴图','仅包含纯色材质的模型无需复制外部贴图。');
}
function texturePill(r){
    return !r.used?pill('未使用'):r.multiple?pill('多项候选','warn'):r.repair?pill('已匹配','good'):r.status!=='ok'?pill(labels[r.status],'warn'):r.duplicate!=null?pill('重复 #'+r.duplicate,'purple'):pill(r.format||'正常','');
}
function textureDetail(i){
    const r=tex.rows[i];if(!r)return;
    modal('贴图 #'+i,`<div class="stack">
       ${thumb(i,null,'tex-preview')}<div class="row wrap">${texturePill(r)}<span>${r.width?r.width+' × '+r.height+' · ':''}${size(r.size)}</span>
       ${r.used?pill('引用中','good'):''}</div>
       <div><h4>原始路径</h4><p class="path">${esc(r.path)}</p></div>
       ${r.repair?note('将引用找到的文件 · '+r.repair,'good'):''}
       ${r.multiple?note('找到 '+r.multiple+' 个同名文件，请缩小查找目录。','warn'):''}
       ${r.hash?`<div><h4>SHA-256</h4><p class="path smalltext">${r.hash}</p></div>`:''}
       </div>`,btn('close','完成','','primary'),'wide','texture');
}
function saveRules(){
    if(!store('rules',S.rules))throw new Error('词典超出本地容量');
}
export async function act(a,v){
    switch(a){
        case 'filterMat':filter=v;rangeStart=0;drawGroups();drawTable(true);break;
        case 'texFilter':filter=v;rangeStart=0;drawTextures();break;
        case 'texDetails':textureDetail(+v);break;
        case 'pageBack':case 'pageNext':rangeStart=Math.max(0,rangeStart+(a==='pageNext'?250:-250));if(tex)drawTextures();else drawTable(true);break;
        case 'resetFilter':term='';filter='all';rangeStart=0;$('#filter').value='';drawGroups();drawTable(true);break;
        case 'editRow':editOne(+v);break;
        case 'revertRow':applyEdits({[v]:null});break;
        case 'confirmRow':{
            const cn=entered('newName'),group=entered('groupName'),keep=$('[data-key=keepRule]')?.checked;
            applyEdits({[v]:{cn,group}});
            if(keep){S.rules={...S.rules,[rows[+v].orig]:{cn,group}};saveRules();notice('已加入个人词典')}
            break;
        }
        case 'clearSelect':selected.clear();drawTable();break;
        case 'bulk':bulk();break;
        case 'applyBulk':{
            const group=entered('groupName'),from=entered('findText'),to=entered('replaceText'),prefix=entered('prefixText'),suffix=entered('suffixText');
            if(!group&&!from&&!prefix&&!suffix)throw new Error('请设置至少一项修改');
            const changes={};for(const i of selected){const r=rows[i];changes[i]={group:group||r.group,cn:prefix+(from?r.cn.split(from).join(to):r.cn)+suffix}}
            applyEdits(changes);notice('已更新 '+selected.size+' 个材质');break;
        }
        case 'dictionary':dictionary();break;
        case 'removeRule':delete S.rules[v];saveRules();dictionary();break;
        case 'importRules':{
            const path=(await pick('csv','选择 UTF-8 材质对照表'))[0];if(!path)return;
            const rules=await call('rules',{path});S.rules={...S.rules,...rules};saveRules();dictionary();break;
        }
        case 'useRules':close();S.refresh();break;
        case 'distinct':{
            const r=rows.filter(guess).length,m=rows.filter(r=>r.missing).length;
            const n=rows.length-new Set(rows.map(r=>(S.p.material.tag?r.group:'')+r.cn.toLowerCase())).size;
            modal('导出前检查',`<div class="stack">${note('将输出 '+rows.length+' 个材质，自动编号 '+n+' 个重名项。分组不会改变材质顺序。','purple')+note(r+' 个翻译建议复核，'+m+' 个贴图路径需检查。',r+m?'warn':'good')}
              ${m?btn('go','前往贴图整理','texture','tonal','','textures'):''}</div>`,btn('close','完成','','primary'),'','rule');break;
        }
        case 'editReset':S.remember();delete S.p.edits[source.sha];S.mark();S.refresh();notice('已还原当前模型的自动翻译','','撤销',()=>document.querySelector('[data-act=undo]').click());break;
        case 'solo':solo=!solo;$('[data-act=solo]').classList.toggle('selected',solo);drawInfo();break;
        case 'resetView':stage.reset();stage.draw();break;
        case 'csvMaterial':case 'writeMaterial':await write(a==='csvMaterial');break;
        case 'rescan':S.refresh();break;
        case 'scanFolder':case 'unsetFolder':{
            const folder=a==='unsetFolder'?'':await choose(S.p.tex.search,'查找缺失贴图');
            if(folder||a==='unsetFolder'){S.remember();S.p.tex.search=folder;S.mark();S.refresh()}break;
        }
        case 'texCSV':case 'writeTex':{
            await runExport('exportTextures',{...texArgs(),reportOnly:a==='texCSV'},a==='texCSV'?'贴图清单已导出':'模型整理完成',r=>r.count!=null?note('已复制 '+r.count+' 张贴图，其中缩放 '+r.converted+' 张，共 '+size(r.size),'good'):'');break;
        }
    }
}
export function change(k,v,el){
    if(k==='choice'){
        previous=+el.dataset.id;v?selected.add(previous):selected.delete(previous);drawSelection();setFocus(previous);
    }else if(k==='allRows'){
        for(const i of subset)v?selected.add(i):selected.delete(i);drawTable();
    }else if(k==='material.tag'||k==='material.prefix'){computeNames();drawTable();drawInfo()}
    else if(k==='material.bundle')destination();
    else if(k==='tex.hash')S.refresh();
}
export function live(k,v){
    if(k==='query'){term=v;rangeStart=0;tex?drawTextures():drawTable(true)}
}
export function unmount(){id=0;stage.detach();++inflight}

