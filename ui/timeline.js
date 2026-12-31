import {$,$$,esc,ic,ib,btn,pill,section,heading,empty,field,num,select,toggle,slider,seg,note,notice,fail,S,call,meta,fmt,base,sec,pick,runExport,clamp} from './common.js';
import {defaults} from './project.js';

let serial,src,curr='',timeout,revision=0,adv=false,drag=null;
const ids=['bone','morph','camera','light','shadow','ik'];
const icons=['accessibility_new','sentiment_satisfied','videocam','light_mode','wb_shade','ad_units'];
const active=()=>serial===S.serial&&S.page==='timeline';
const path=()=>S.p.time.path||S.p.paths.motion||S.p.paths.camera||'';
const other=()=>path()===S.p.paths.camera?S.p.paths.motion:path()===S.p.paths.motion?S.p.paths.camera:'';
const args=()=>({...S.p.time,path:path(),pair:S.p.time.paired?other():'',wav:S.p.time.cutAudio?S.p.paths.audio:''});
function files(){
    const choices=[...new Set([S.p.paths.motion,S.p.paths.camera,S.p.time.path].filter(Boolean))].map(f=>[f,(f===S.p.paths.motion?'动作 · ':f===S.p.paths.camera?'镜头 · ':'')+base(f)]);
    return (choices.length?select('timeFile','',path(),choices,'','aria-label="源 VMD"').replace('class="field"','class="field model-select"'):'')+btn('importTime','选择 VMD','add','outline');
}
function trackMarkup(){
    const keep=S.p.time.tracks;
    return `<div class="clip-editor">
      <div class="between wrap"><div class="min0 grow"><h2 class="clip" title="${esc(path())}">${esc(base(path()))}</h2>
      <p class="clip">${esc(src.name||'未命名')}  ·  ${fmt(src.total)} 条记录  ·  ${sec(src.end/30)}</p></div>
      ${pill('30 fps','purple','schedule')}</div>
      <div class="track-board" id="board"><div class="track-row"><div class="track-first">保留轨道</div><div class="track-scale">${Array.from({length:5},(_,i)=>`<span>${fmt(Math.round(i*src.end/4))}</span>`).join('')}</div><div></div></div>
      ${src.tracks.map(t=>{
        const bins=src.peaks[ids.indexOf(t.id)],max=Math.max(...bins,1);
        return `<div class="track-row" data-chan="${t.id}"><label class="track-first" title="${t.channels} 个通道 · 第 ${t.first} 至 ${t.last} 帧"><input data-key="track" data-track="${t.id}" type="checkbox" ${keep.includes(t.id)?'checked':''}>${esc(t.label)}</label>
          <div class="bars">${bins.map(v=>`<i style="height:${v?10+90*Math.sqrt(v/max):0}%"></i>`).join('')}</div>
          <span class="track-count">${fmt(t.count)}</span></div>`;
      }).join('')}
      <div class="track-row ruler-foot"><div></div><div class="track-scale"><small>0 帧</small><small>拖动选取区间</small><small>${fmt(src.end)} 帧</small></div></div>
      <div class="track-overlay" id="trim"><div id="slice"><b></b><b></b></div></div></div>
      <div class="between wrap"><div id="time-trim-info" class="row wrap"></div>${btn('timeAll','选取全段','select_all','text sm')}</div></div>`;
}
function shots(){
    if(!src.shots.length){
        return `<div class="table-head">${section('轨道信息','equalizer')}</div><div class="data-scroll"><table class="data-table">
        <thead><tr><th>轨道</th><th>通道数</th><th>起始帧</th><th>结束帧</th><th>冲突记录</th></tr></thead>
        <tbody>${src.tracks.map(t=>`<tr><td>${esc(t.label)}</td><td>${fmt(t.channels)}</td><td>${fmt(t.first)}</td><td>${fmt(t.last)}</td><td>${t.dupes?pill(t.dupes+' 条','warn'):pill('无','good')}</td></tr>`).join('')}</tbody></table></div>`;
    }
    return `<div class="table-head">${section('分镜表 · '+src.shots.length+' 段','movie_filter',btn('exportSheet','导出 CSV','table_view','tonal sm'))}</div>
      <div class="data-scroll"><table class="data-table shot-table"><thead><tr><th>分镜</th><th>帧范围</th><th>时长</th><th>视角</th><th>距离</th><th></th></tr></thead>
      <tbody>${src.shots.slice(0,3000).map((s,i)=>`<tr><td>${pill('#'+s.index,'purple')}</td><td>${s.start} – ${s.end}</td><td>${fmt(s.sec)} s</td><td>${s.fov}°</td><td>${s.distance}</td><td>${ib('takeShot','content_cut','选取该段',i,'small')}</td></tr>`).join('')}</tbody></table></div>
      <div class="data-foot">${src.shots.length>3000?'预览前 3000 段 · CSV 包含全部':'根据源文件中相邻帧的突变估计切镜，剪刀可选取对应区间。'}</div>`;
}
function settings(){
    const v=S.p.time;
    $('#time-settings').innerHTML=`<div class="panel-head"><h2>调整时间轴</h2>${ib('timeReset','restart_alt','重置时间轴参数','','small')}</div>
       <div class="panel-body stack">
       <div class="grid2">${num('time.start','起始帧',v.start,0,4294967295)+num('time.end','结束帧 · 含',v.end,0,4294967295,1,'','placeholder="'+src.end+'"')}</div>
       <div class="grid2">${num('time.speed','速度倍率',v.speed,.01,100,.01)+num('time.offset','偏移帧数',v.offset,-9999999,9999999)}</div>
       <div class="quick-rates">${[.5,.75,1,1.25,1.5,2].map(x=>btn('speedTo',x+'×','','ghost sm','切换至 '+x+' 倍速',x)).join('')}</div>
       ${other()?toggle('time.paired','动作与镜头联动',v.paired,'另一份保留全部轨道，并同步应用裁剪、速度、偏移和镜像。'):''}
       ${S.p.paths.audio?toggle('time.cutAudio','同步裁剪 WAV',v.cutAudio,'需要 1 倍速、零偏移、从 0 开始。按选中区间另存副本。'):''}
       ${toggle('time.zero','从第 0 帧开始',v.zero,'关闭时按截取起点保留原位置，再应用偏移。')}
       ${toggle('time.mirror','水平镜像',v.mirror,'交换含左、右字样的骨骼、表情和 IK。')}
       ${select('time.conflict','同轨同帧冲突',v.conflict,[['last','保留较晚记录'],['first','保留较早记录'],['error','中止导出并提示']])}
       ${src.tracks.some(t=>t.id==='morph')?slider('time.gain','表情强度',v.gain,0,5,.05,'×')+toggle('time.clamp','倍率调整后限制在 0–1',v.clamp):''}
       ${src.shots.length?num('time.threshold','切镜阈值',v.threshold,.1,8,.1,'数值越高，检测到的突变越少。'):''}
       ${note('只保留选中轨道与区间内的原关键帧，不会在裁剪边界补帧。导出后请检查开头姿势和 IK 状态。','purple','tips_and_updates')}
       </div>
       <div class="time-result" id="time-result"></div><div class="panel-foot">${ib('selectOut','folder_open','选择导出文件夹')+btn('writeTime','导出调整后的 VMD','file_export','primary large')}</div>`;
}
function drawRange(start=S.p.time.start,end=S.p.time.end){
    if(!active()||!$('#slice'))return;
    const last=end===''?src.end:end;
    const left=100*start/(src.end+1),right=100*(last+1)/(src.end+1);
    $('#slice').style.left=clamp(left,0,100)+'%';$('#slice').style.width=clamp(right-left,0,100-left)+'%';
    $('#time-trim-info').innerHTML=pill(start+' – '+last+' 帧','purple','content_cut')+pill('约 '+fmt((Math.max(0,last-start+1)/(30*S.p.time.speed)).toFixed(3))+' 秒','');
}
async function estimate(){
    const n=++revision;drawRange();
    try{
        const result=await call('reshape',args());
        if(!active()||n!==revision)return;
        $('#time-result').innerHTML=`<div class="between"><strong>输出末帧 ${fmt(result.info.end)}</strong>${pill(fmt(result.info.total)+' 条记录','good')}</div><small>裁去 ${fmt(result.dropped)} 条区间外记录 · 合并 ${fmt(result.conflicts)} 条冲突</small>${result.partner?`<small class="clip">联动末帧 ${fmt(result.partner.end)} · ${esc(base(other()))}</small>`:''}`;
        $('[data-act=writeTime]').disabled=false;
    }catch(e){
        if(!active()||n!==revision)return;
        $('#time-result').innerHTML=note(e.message,'warn','warning');
        $('[data-act=writeTime]').disabled=true;
    }
}
function bind(){
    const el=$('#trim');
    const frame=e=>clamp(Math.round((e.clientX-el.getBoundingClientRect().x)/el.clientWidth*src.end),0,src.end);
    el.onpointerdown=e=>{if(e.button!==0)return;drag=frame(e);el.setPointerCapture(e.pointerId);drawRange(drag,drag)};
    el.onpointermove=e=>{if(drag!=null)drawRange(Math.min(drag,frame(e)),Math.max(drag,frame(e)))};
    el.onpointerup=e=>{if(drag!=null){apply({start:Math.min(drag,frame(e)),end:Math.max(drag,frame(e))});drag=null}};
    el.onlostpointercapture=()=>{drag=null;drawRange()};
}
function apply(params){
    S.remember();Object.assign(S.p.time,params);S.mark();settings();estimate();
}
export async function mount(page,n){
    serial=n;curr=path();drag=null;
    if(!curr){
        $('#main').innerHTML=heading('VMD 时间轴','',files())+`<div class="card page-empty">${empty('view_timeline','加入一份 VMD','查看骨骼、表情、相机、灯光、阴影和 IK 轨道，裁剪并导出副本。',btn('importTime','选择 VMD','add','primary'))}</div>`;return;
    }
    const result=await call('inspectVmd',{path:curr,threshold:S.p.time.threshold});
    if(n!==S.serial)return;
    src=result;
    $('#main').innerHTML=heading('VMD 时间轴','裁剪、镜像与变速',files())+
     `<div class="split"><div class="tools-left"><section class="card">${trackMarkup()}</section><section class="card data-panel" id="time-shots">${shots()}</section></div><aside class="card panel" id="time-settings"></aside></div>`;
    settings();bind();estimate();
}
function selectFile(file){
    S.remember();S.p.time={...defaults().time,path:file};S.mark();S.refresh();
}
export async function act(a,v){
    switch(a){
        case 'importTime':{const f=(await pick('vmd','选择源 VMD'))[0];if(f){await call('inspectVmd',{path:f});selectFile(f)}break}
        case 'timeReset':apply({...defaults().time,path:curr});S.refresh();break;
        case 'speedTo':apply({speed:+v});break;
        case 'takeShot':apply({start:src.shots[+v].start,end:src.shots[+v].end});break;
        case 'timeAll':apply({start:0,end:''});break;
        case 'exportSheet':await runExport('exportTime',{...args(),sheetOnly:true},'分镜表已生成',r=>note('来自原镜头，共 '+r.count+' 段。','good'));break;
        case 'writeTime':await runExport('exportTime',args(),'时间轴副本已生成',r=>note('末帧 '+fmt(r.info.end)+'，共 '+fmt(r.info.total)+' 条记录，合并了 '+fmt(r.conflicts)+' 个冲突。','good'));break;
    }
}
export async function change(k,v,el){
    if(k==='timeFile')return selectFile(v);
    if(k==='track'){
        S.remember();const set=new Set(S.p.time.tracks);
        v?set.add(el.dataset.track):set.delete(el.dataset.track);S.p.time.tracks=[...set];S.mark();
    }
    if(k==='time.threshold'){
        const n=serial,r=await call('inspectVmd',{path:curr,threshold:v});
        if(n!==S.serial)return;
        src=r;$('#time-shots').innerHTML=shots();
    }
    if(k==='track'||k.startsWith('time.'))estimate();
}
export function unmount(){serial=-1;revision++;drag=null}
