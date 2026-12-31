import {$,$$,ic,ib,btn,pill,esc,base,section,heading,empty,asset,field,num,select,toggle,slider,seg,opts,note,notice,fail,S,call,meta,fmt,runExport,clamp} from './common.js';
import {defaults} from './project.js';
import {pick,dir,modal,close} from './common.js';

let tab='bone',channel='all',side='map',term='',mp=null,serial=0,offset=0;
const label=k=>k==='bone'?'骨骼':'表情';
const match=()=>S.p.changes[tab];
const options=k=>mp[k].defs.filter(o=>o.ok).map(o=>o.name);
function row(id){
    const r=mp[tab].rows[id],edit=match()[r.code]||{},text=edit.name||r.name,
        ok=mp[tab].defs.some(t=>t.name===text&&t.ok),skip=!!edit.skip;
    return `<tr data-row="${id}" class="${skip?'skipped':''}">
      <td><input type="checkbox" aria-label="保留 ${esc(r.name)}" data-key="retain" data-id="${id}" ${skip?'':'checked'}></td>
      <td><strong class="clip" title="${esc(r.name)}">${esc(r.name||'空名')}</strong><small>${fmt(r.count)} 帧</small></td>
      <td>${skip?pill('跳过'):!S.p.paths.target?pill('未比对'):ok?pill(r.name===text?'同名':'已改名','good'):pill(r.suggest?'有建议':'待确认','warn')}</td>
      <td><div class="row gap4"><input type="text" data-key="renameTrack" data-id="${id}" maxlength="60" list="names-${tab}" aria-label="目标轨道名" ${skip?'disabled':''} placeholder="${esc(r.name)}" value="${esc(edit.name||'')}">
      ${!skip&&!ok&&r.suggest?ib('mapOne','auto_fix_high','使用建议 · '+r.suggest,id,'small tonal'):''}</div></td>
      ${tab==='morph'?`<td><input type="number" data-key="mapGain" data-id="${id}" aria-label="表情强度" min="0" max="5" step=".01" value="${edit.gain??1}" ${skip?'disabled':''}></td>`:''}
      <td>${ib('mapReset','restart_alt','恢复该行',id,'small')}</td>
    </tr>`;
}
function table(reset=false){
    const host=$('#map-table');if(!host)return;
    const y=host.scrollTop,source=mp[tab].rows;
    const filtered=[];
    for(let i=0;i<source.length;i++){
        const r=source[i],c=match()[r.code];
        if(channel==='miss'&&r.exact||channel==='edit'&&!c)continue;
        if(term&&![r.name,r.suggest,c?.name||''].some(s=>s.toLowerCase().includes(term.toLowerCase())))continue;
        filtered.push(i);
    }
    const visible=filtered.slice(offset,offset+200);
    const inputs=opts(options(tab));
    host.innerHTML=visible.length?`<datalist id="names-${tab}">${inputs}</datalist>
       <table class="data-table map-table"><colgroup><col style="width:49px"><col style="width:24%"><col style="width:86px"><col>${tab==='morph'?'<col style="width:77px">':''}<col style="width:43px"></colgroup>
       <thead><tr><th>留</th><th>动作轨道</th><th>匹配</th><th>目标名 · 空白保留</th>${tab==='morph'?'<th>强度</th>':''}<th></th></tr></thead>
       <tbody>${visible.map(row).join('')}</tbody></table>
       ${filtered.length>200?`<div class="page-step">${btn('mapPage','上一页','','ghost sm','',-1,offset?'':'disabled')+btn('mapPage','下一页','','ghost sm','',1,offset+200<filtered.length?'':'disabled')}</div>`:''}`:
       empty('account_tree',source.length?'没有匹配的轨道':'当前动作没有'+label(tab)+'轨道',source.length?'清除筛选条件后重试。':'请选择包含对应轨道的 VMD。',source.length?'':btn('pick','选择动作','add','primary','','motion'));
    host.scrollTop=reset?0:y;
    $('#map-foot').innerHTML=`<span>显示 ${visible.length} / ${filtered.length} · 已编辑 ${Object.keys(match()).length} 条</span><span>${S.p.paths.target?'同名 '+source.filter(r=>r.exact).length+' / '+source.length:'未加入目标 PMX'}</span>`;
}
function scope(){
    $('#map-scope').innerHTML=seg('mapTab',tab,[['bone','骨骼 · '+mp.bone.rows.length,'accessibility_new'],['morph','表情 · '+mp.morph.rows.length,'sentiment_satisfied']],'small')+
        btn('renameSuggested','应用建议','auto_fix_high','tonal sm','按标准化名称和模型英文名匹配');
    $('#map-filters').innerHTML=`<div class="search grow">${ic('search',20)}<input data-key="query" aria-label="搜索轨道" placeholder="搜索轨道名" value="${esc(term)}"></div>${select('mapScope','',channel,[['all','全部轨道'],['miss','未同名'],['edit','已修改']],'','aria-label="轨道筛选"')}`;
    table(true);
}
function panel(){
    const a=S.p.blink,model=S.p.paths.target;
    const list=options('morph'),map=side==='map';
    $('#map-options').innerHTML=`<div class="panel-head">${seg('mapSide',side,[['map','轨道设置','account_tree'],['blink','生成眨眼','visibility']],'full')}</div>
      <div class="panel-body stack">
      ${asset('target',true)+asset('motion',true)}
      ${map?`
         ${section('映射导出','drive_file_move')}
         ${toggle('map.only','只提取表情',S.p.map.only,'移除骨骼、镜头、灯光、阴影与 IK。')+
             toggle('map.stamp','更新 VMD 模型名',S.p.map.stamp,'使用当前目标模型的日文名。')}
         ${note('仅修改指定名称和表情强度。VMD 名称最多 15 字节，需支持 CP932 编码。改名不会自动转换骨骼的局部坐标系。','purple','tips_and_updates')}
         ${btn('mapClear','清除全部映射','restart_alt','outline')}
         ${model?btn('listMorph','查看模型表情 · '+mp.morph.defs.length,'list','text'):''}
         `:`
         ${field('blink.name','目标眨眼表情',a.name,'list="blinkOptions" maxlength="32"')}
         <datalist id="blinkOptions">${opts(list)}</datalist>
         <div class="grid2">${num('blink.start','起始帧',a.start,0,500000)+num('blink.end','结束帧',a.end,4,500000)}</div>
         <div class="grid2">${num('blink.lo','最短间隔',a.lo,8,1000)+num('blink.hi','最长间隔',a.hi,8,5000)}</div>
         <div class="grid3">${num('blink.close','闭眼帧',a.close,1,15)+num('blink.hold','保持帧',a.hold,0,15)+num('blink.open','睁眼帧',a.open,1,20)}</div>
         ${slider('blink.power','闭眼强度',a.power,0,1,.01,'×')+num('blink.seed','随机种子',a.seed,0,2147483647,1,'相同数值可重现同一组眨眼。')}
         ${model&&!list.includes(a.name)?note('模型中未找到这个表情名，请在列表中选择。','warn','warning'):note('生成独立的表情 VMD。已有眨眼时请先确认是否重叠。')}
         `}</div>
      <div class="panel-foot">${ib('selectOut','folder_open','选择导出文件夹')+btn(map?'writeMap':'writeBlink',map?'导出映射 VMD':'导出眨眼 VMD','file_export','primary large')}</div>`;
}
export async function mount(page,n){
    serial=n;term='';channel='all';offset=0;
    const data=await call('map',S.payload());
    if(n!==S.serial)return;
    mp=data;
    if(!mp[tab].rows.length)tab=mp.bone.rows.length?'bone':mp.morph.rows.length?'morph':'bone';
    $('#main').innerHTML=heading('轨道映射','修正骨骼与表情对应关系',S.models()+btn('openOverlay','合入表情','merge','tonal')+btn('pick','选择动作','add','outline','','motion'))+
      `<div class="split"><div class="card data-panel"><div class="data-head"><div class="between wrap" id="map-scope"></div><div id="map-filters" class="row"></div></div>
        <div class="data-scroll" id="map-table"></div><div class="data-foot" id="map-foot"></div></div><aside class="panel card" id="map-options"></aside></div>`;
    scope();panel();
}
function apply(i,change){
    const r=mp[tab].rows[i],m=match();
    if(!change)delete m[r.code];
    else{
        const out={skip:false,name:'',gain:1,...m[r.code],...change};
        if(!out.skip&&(!out.name||out.name===r.name)&&out.gain===1)delete m[r.code];
        else m[r.code]=out;
    }
}
export async function act(a,v){
    switch(a){
        case 'mapTab':tab=v;term='';channel='all';offset=0;scope();break;
        case 'mapSide':side=v;panel();break;
        case 'openOverlay':overlayDialog();break;
        case 'pickOverlay':{
            const f=(await pick('vmd','选择附加表情 VMD',false,dir(S.p.overlay.extra)))[0];
            if(f){S.remember();S.p.overlay.extra=f;S.mark();overlayDialog()}break;
        }
        case 'historyOverlay':S.remember();S.p.overlay.extra=v;S.mark();overlayDialog();break;
        case 'saveOverlay':{
            const input=overlayArgs();await call('overlay',input);close();
            await runExport('exportOverlay',input,'表情已合入动作',r=>note('输出 '+r.count+' 条表情记录。骨骼、IK 等其他轨道保持原样。','good'));break;
        }
        case 'mapPage':offset=Math.max(0,offset+Number(v)*200);table(true);break;
        case 'mapClear':S.remember();S.p.changes=defaults().changes;S.mark();table();break;
        case 'mapOne':case 'mapReset':S.remember();apply(+v,a==='mapOne'?{name:mp[tab].rows[+v].suggest}:null);S.mark();table();break;
        case 'renameSuggested':{
            let count=0;
            const used=new Set(mp[tab].rows.map(r=>match()[r.code]?.name||r.name));
            S.remember();
            for(const [i,r] of mp[tab].rows.entries())if(!r.exact&&r.suggest&&!match()[r.code]&&!used.has(r.suggest)){
                apply(i,{name:r.suggest});used.add(r.suggest);count++;
            }
            S.mark();table();notice(count?'已应用 '+count+' 个唯一匹配的建议':'没有新的唯一匹配建议');break;
        }
        case 'listMorph':{
            const {modal,close}=await import('./common.js');
            const groups=['系统','眉毛','眼睛','嘴部','其他'];
            modal('模型表情',`<div class="stack tight">${mp.morph.defs.map(t=>`<div class="row">${pill(groups[t.group]||'其他','purple')}<span class="selectable grow">${esc(t.name)}</span>${t.ok?btn('setBlink','用作眨眼','','text sm','',t.name):pill('名称过长或编码受限','warn')}</div>`).join('')||note('模型没有表情。')}</div>`,btn('close','完成','','primary'),'wide','face');break;
        }
        case 'setBlink':{const {close}=await import('./common.js');close();S.remember();S.p.blink.name=v;side='blink';panel();S.mark();break}
        case 'writeMap':
            if(!S.p.paths.motion)throw new Error('请先加入源动作 VMD');
            await runExport('exportMap',{...S.payload(),...S.p.map,changes:S.p.changes},'映射副本已生成',r=>note('处理了 '+r.count+' 条轨道设置，请在目标模型上核对。','good'));break;
        case 'writeBlink':await runExport('blink',S.p.blink,'眨眼动作已生成',r=>note('已写入 '+r.count+' 条表情关键帧。','good'));break;
    }
}
export function change(k,v,el){
    if(k==='mapScope'){channel=v;offset=0;table(true);return}
    if(['renameTrack','retain','mapGain'].includes(k)){
        if(k==='mapGain'&&(v===''||!el.validity.valid)){table();throw new Error('强度范围为 0 至 5')}
        S.remember();apply(+el.dataset.id,k==='renameTrack'?{name:v.trim()}:k==='retain'?{skip:!v}:{gain:v});S.mark();table();
    }
    if(k==='blink.name')panel();
    if(k.startsWith('overlay.'))overlayCheck();
}
export function live(k,v){if(k==='query'){term=v;offset=0;table(true)}}
export function unmount(){serial=0}

let overlayRevision=0;
const overlayArgs=()=>({motion:S.p.paths.motion,...S.p.overlay});
function overlayDialog(){
    if(!S.p.paths.motion)throw new Error('请加入要接收表情的动作 VMD');
    const o=S.p.overlay;
    const recent=S.history.filter(r=>r.files.includes('音量口型.vmd')||r.files.includes('眨眼.vmd')||r.files.includes('表情.vmd')).slice(0,4);
    modal('合入表情',`<div class="stack">${note('底层文件为原动作 '+base(S.p.paths.motion)+'。只合入第二份文件的表情记录。当前页未导出的改名不会写入。','purple','merge')}
       <div class="between"><div class="min0"><span>补充表情</span><strong class="clip" title="${esc(o.extra)}">${esc(base(o.extra)||'请选择表情 VMD')}</strong></div>${btn('pickOverlay','选择文件','folder_open','tonal sm')}</div>
       ${recent.length?`<div class="stack tight"><small>最近导出的表情</small>${recent.map(r=>{
           const f=r.files.find(x=>x.endsWith('vmd')),path=r.folder+'\\'+f;
           return btn('historyOverlay',f+' · '+new Date(r.when).toLocaleTimeString('zh-CN'),'history','ghost sm',path,path);
       }).join('')}</div>`:''}
       <div class="grid2">${num('overlay.offset','补充表情偏移 · 帧',o.offset,-9999999,9999999)+num('overlay.gain','补充表情倍率',o.gain,0,5,.01)}</div>
       ${select('overlay.policy','存在同名表情时',o.policy,[['extra','只替换冲突帧 · 补充记录优先'],['base','只保留冲突帧中的原动作记录'],['replace','用补充文件替换整条同名表情'],['abort','存在同名轨道就停止']])}
       <div id="overlay-test"></div></div>`,btn('close','取消','','text')+btn('saveOverlay','另存动作副本','save_as','primary','','','disabled'),'wide','merge');
    overlayCheck();
}
async function overlayCheck(){
    const n=++overlayRevision,input=overlayArgs();
    if(!input.extra||!$('#overlay-test'))return;
    $('[data-act=saveOverlay]').disabled=true;
    try{
        const r=await call('overlay',input);
        if(n!==overlayRevision||!$('#overlay-test'))return;
        $('#overlay-test').innerHTML=note('补充 '+fmt(r.inserted)+' 条，合并或移除 '+fmt(r.removed)+' 条。最终 '+fmt(r.count)+' 条表情记录。'+(r.shared.length?'同名表情 · '+r.shared.slice(0,18).join('、'):''),r.shared.length?'warn':'good');
        $('[data-act=saveOverlay]').disabled=false;
    }catch(e){if(n===overlayRevision&&$('#overlay-test'))$('#overlay-test').innerHTML=note(e.message,'warn','warning')}
}
