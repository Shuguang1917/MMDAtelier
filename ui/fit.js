import {$,$$,esc,ic,ib,btn,pill,note,seg,section,heading,empty,asset,field,num,select,toggle,slider,modal,close,notice,fail,call,S,output,meta,has,fmt,sec,base,clamp,runExport,debounce} from './common.js';
import {autosave,defaults} from './project.js';
import {showPresets,savePreset,removePreset,usePreset} from './presets.js';
import {cache,busy} from './common.js';
import {stage} from './scene.js';
import {renderOptions,setBudget,PreviewClock} from './performance.js';
import {auditDialog,shotList,shotEdit,applyShot} from './shots.js';
let physicsInfo='',advanced=false,compare='after',expanded=false,orbit=false,playing=false,timer=0,frame=0,end=0,stats=null,request=0,current=0,keys=[],rate=1,viewObserver=null,stopDrag=null;
const live=()=>current===S.serial&&S.page==='fit';
let music=null,masterAudio=false,confirmed=null,dragging=null;
function disconnectAudio(){
    if(music){music.onerror=null;music.pause();music.removeAttribute('src');music.load();music=null}
    masterAudio=false;
}
function updateSound(){
    const b=$('[data-act=audioFollow]');if(!b)return;
    b.classList.toggle('selected',!!music);
    b.title=music?'关闭音乐跟随':'随预览播放项目 WAV';
    b.innerHTML=ic(music?'volume_up':'volume_off',20);
}
async function audioFollow(){
    play(false);
    if(music){disconnectAudio();updateSound();return}
    const token=current;
    const r=await busy('正在准备试听波形',()=>call('audio',{path:S.p.paths.audio}),true);
    if(token!==S.serial)return;
    music=new Audio();music.volume=.64;music.preload='auto';
    music.onerror=()=>{disconnectAudio();updateSound();notice('WAV 试听不可用，请检查文件格式。','warn')};
    music.src=cache(r.audio);music.load();music.playbackRate=rate;masterAudio=false;
    updateSound();notice('已启用音乐跟随，按空格开始播放');
}
const kindLabels={camera:'镜头',motion:'动作',both:'动作与镜头'};
const presets={
    natural:{mode:1,focus:'auto',mix:1,zoom:1,smooth:2,dx:0,dy:0,dz:0,fov:0,roll:0},
    wide:{mode:1,focus:'auto',mix:.85,zoom:1.13,smooth:2,dx:0,dy:0,dz:0,fov:0,roll:0},
    eyes:{mode:2,focus:'eyes',mix:1,zoom:1.025,smooth:3,dx:0,dy:0,dz:0,fov:0,roll:0}
};
function controls(){
    const a=S.p.fit,cam=a.kind!=='motion',motion=a.kind!=='camera';
    const group=seg('kind',a.kind,[['camera','仅镜头'],['both','联动导出'],['motion','仅动作']],'full');
    const references=!S.p.paths.source?num('fit.ref','原角色头骨高度',a.ref,.01,9999,.01,'未指定参考模型时，使用「頭」骨的 Y 坐标估算。'):'';
    const presetsBar=`<div class="field"><span>快速预设</span><div class="presets">${[['natural','自然','auto_awesome'],['wide','留白','fit_screen'],['eyes','特写','face']].map(([k,label,icon])=>btn('preset',label,icon,'ghost sm',({natural:'恢复自然构图参数',wide:'拉远 13%，留出更多画面边缘',eyes:'逐帧跟随眼部，平滑 3 帧'})[k],k)).join('')}</div></div>`;
    const cameraBase=cam?`${presetsBar}${select('fit.mode','构图方式',a.mode,[[1,'智能构图 · 原关键帧'],[2,'智能构图 · 逐帧采样'],[0,'等比缩放 · 按头骨高度']])}
        ${a.mode!==0?select('fit.focus','构图重心',a.focus,[['auto','自动 · 眼部、肩部与髋部'],['eyes','眼睛 · 适合特写'],['chest','肩部 · 上半身'],['waist','髋部 · 全身动作']]):''}
        ${slider('fit.zoom','镜头距离',a.zoom,.3,2,.01,'×')}
        ${slider('fit.dy','垂直偏移',a.dy,-5,5,.01,'')}
        ${a.mode===2?slider('fit.smooth','补偿平滑半径',a.smooth,0,15,1,'帧',0):''}`:'';
    const advancedCam=cam?`${select('fit.mode','构图方式',a.mode,[[1,'智能构图 · 原关键帧'],[2,'智能构图 · 逐帧采样'],[0,'等比缩放 · 按头骨高度']])}
        ${a.mode!==0?select('fit.focus','构图重心',a.focus,[['auto','自动 · 眼部、肩部与髋部'],['eyes','眼睛 · 适合特写'],['chest','肩部 · 上半身'],['waist','髋部 · 全身动作']]):''}
        <div class="grid3">${num('fit.dx','偏移 X',a.dx,-1000,1000,.01)+num('fit.dy','偏移 Y',a.dy,-1000,1000,.01)+num('fit.dz','偏移 Z',a.dz,-1000,1000,.01)}</div>
        <div class="grid2">${num('fit.fov','视角增量 °',a.fov,-160,160)+num('fit.roll','滚转增量 °',a.roll,-180,180,.1)}</div>
        ${num('fit.zoom','精确距离倍率',a.zoom,.1,10,.01)}
        ${a.mode?slider('fit.mix','局部比例补偿',a.mix,0,1,.01,'×'):''}
        ${a.mode?slider('fit.lock','屏幕位置补偿',a.lock,0,1,.01,'×')+slider('fit.lockMax','单帧补偿上限',a.lockMax,.005,.5,.005,'×',3)+note('仅在参考锚点可见时，按画面高度限制修正量。自动重心使用双眼中点。逐帧补偿较强时请检查抖动。'):''}
        <div class="row wrap">${btn('shots','分镜微调'+(a.shots.length?' · '+a.shots.length:''),'tune','tonal sm')+btn('audit','构图巡检','troubleshoot','ghost sm')}</div>
        ${a.mode===2?slider('fit.smooth','平滑半径',a.smooth,0,15,1,'帧',0)+
            toggle('fit.simplify','智能精简关键帧',a.simplify,'保留原镜头时间点，按预览误差补点。新增帧点分割的区间使用线性插值。')+
            (a.simplify?slider('fit.tolerance','精简容差',a.tolerance,.05,3,.05,'%')+
             note('从 0.5% 开始，数值越小越接近逐帧版。误差按 30 fps 的锚点投影、镜头位置、角度和距离综合估计。'):''):''}
        <hr>${toggle('fit.range','限定镜头区间',a.range,'按记录帧号生效，边界仍受关键帧插值影响。')}
        ${a.range?`<div class="grid2">${num('fit.from','起始帧',a.from)+num('fit.to','结束帧',a.to)}</div>
            <div class="grid2">${btn('rangeAt','当前帧为起点','first_page','text sm','','from')+btn('rangeAt','当前帧为终点','last_page','text sm','','to')}</div>
            ${num('fit.fade','区间内渐变帧数',a.fade,0,600,1,'区间两端逐步混入修正。设为 0 则直接应用。')}`:''}`:'';
    const actionBase=motion?`${cam?'<hr>':''}${section('动作调整','directions_run')}
        ${slider('fit.stride','水平位移',a.stride,.1,3,.01,'×')+slider('fit.vertical','垂直位移',a.vertical,.1,3,.01,'×')}
        ${num('fit.ground','根骨高度偏移',a.ground,-200,200,.01)}
        ${toggle('fit.collision','手臂避碰',a.collision,'修正前臂与胸前手势，保留手指动作。')}`:'';
    const advancedAction=motion?`${cam?'<hr>':''}${section('手臂避碰','accessibility_new')}
        ${toggle('fit.collision','自动修正手臂',a.collision)}
        ${a.collision?`${slider('fit.margin','肩宽余量',a.margin,-.15,.3,.005,'×',3)}
            <div class="grid2">${num('fit.limit','最大角度 °',a.limit,1,60)+num('fit.passes','迭代次数',a.passes,1,40)}</div>
            ${toggle('fit.hands','胸前手掌与手指避碰',a.hands!==false,'根据躯干表面估算手指位置，手势离身过远时可关闭。')}
            ${toggle('fit.refine','加强局部修正',a.refine,'对剩余的碰撞逐点修正，并向前后两帧平滑。')}
            ${note('修正的上臂和肘部将按帧烘焙。贴脸或抱臂被推开时，请减小余量或关闭避碰。')}`:''}
        <div class="grid2">${num('fit.stride','水平倍率',a.stride,.1,5,.01)+num('fit.vertical','垂直倍率',a.vertical,.1,5,.01)}</div>`:'';
    const physics=S.p.paths.motion?`<hr>${section('物理预览','science')}
        ${toggle('fit.physics','Bullet 2.75 · 实验性',a.physics,'只影响「适配后」画面。导出后由 MMD 重新计算物理。')}
        ${a.physics?`${select('fit.physicsSteps','模拟频率',a.physicsSteps,[[1,'30 Hz · 快速'],[2,'60 Hz · 均衡'],[4,'120 Hz · 精细']],'频率只影响物理计算。动作时间轴仍为 30 帧/秒。')}
        <div class="grid2">${num('fit.physicsWarmup','预热帧数',a.physicsWarmup,0,60)+num('fit.physicsGravity','重力',a.physicsGravity,0,30,.1)}</div>
        ${toggle('fit.physicsFloor','地面碰撞',a.physicsFloor,'在 Y = 0 放置水平地面。')}
        ${note('先用第 0 帧预热，再连续计算整段。最多 3601 帧，复杂模型可先在时间轴截取片段。')}`:''}`:'';
    $('#params').innerHTML=`<div class="panel-head"><h2>适配参数</h2><div class="row gap4">${seg('modeTab',advanced?'adv':'simple',[['simple','基础'],['adv','高级']],'small')}${ib('myPresets','bookmarks','我的适配预设','','small')+ib('resetFit','restart_alt','恢复默认参数并清空本项目分镜微调 · 可撤销','','small')}</div></div>
        <div class="panel-body stack fit-fields"><div class="field"><span>导出内容</span>${group}</div>
        ${references}
        ${advanced?advancedCam+advancedAction+physics:cameraBase+actionBase}
        <div id="fit-detail"></div>
        </div>
        <div class="panel-foot">${ib('selectOut','folder_open','输出位置 · '+output())}${btn('fitExport','导出'+kindLabels[a.kind]+(a.kind==='both'?'':' VMD'),'file_export','primary large')}</div>`;
    updateStats();
}
function updateStats(){
    if(!$('#fit-detail'))return;
    $('#fit-detail').innerHTML=stats?`<div class="stack tight"><div class="fit-details"><div class="between"><strong>角色比例</strong>${pill(fmt(stats.scale)+'×','purple')}</div>
        <div class="between"><small>头骨高度</small><span class="mono">${fmt(stats.ref)} → ${fmt(stats.height)}</span></div>
        <div class="between"><small>腿长比例</small><span>${fmt(stats.leg)}×</span></div>
        ${stats.keys?`<div class="between"><small>导出镜头关键帧</small><span>${fmt(stats.keys)}</span></div>`:''}</div>
        ${stats.reduced?note('已从 '+fmt(stats.reduced.dense)+' 帧精简到 '+fmt(stats.reduced.keys)+' 帧。预览回读最大误差指标 '+fmt(stats.reduced.error)+'%。','purple','compress'):''}
        ${stats.log.filter(t=>t.startsWith('Bullet ')||t.includes('固定轴不兼容')||t.includes('代理碰撞帧')||t.startsWith('复查 ')).map(t=>note(t,t.startsWith('复查 ')?'warn':'purple','accessibility_new')).join('')}
        ${(stats.notes||[]).map(t=>note(t,'warn','info')).join('')}</div>`:physicsInfo?note(physicsInfo+'。可加入相机镜头，或改为「仅动作」导出。','purple','science'):note('请加入目标模型和对应 VMD。参考模型与动作有助于提升近景构图精度。');
    $('#fit-summary').innerHTML=stats?`${pill('比例 '+fmt(stats.scale)+'×','purple','straighten')}${stats.keys?pill(fmt(stats.keys)+' 关键帧','','key_visualizer'):''}${stats.sourceShots.length?btn('shots',fmt(stats.sourceShots.length)+' 段分镜','movie_filter','text sm'):''}`:'';
}
function sceneMarkup(){
    return `<div id="theater" class="card theater">
        <div id="stage" class="stage ${S.p.demo?'sample':''}" data-back="${esc(S.p.view.back)}">
          <div class="stage-decoration"></div>
          <div id="viewport"><div class="frame-corners"></div><div class="guide"></div><div id="wipe" hidden><span>${ic('unfold_more',18)}</span></div></div>
          <div class="viewer-bar"><div id="compare"></div><div class="viewer-icons">
            ${ib('shotHere','tune','微调当前分镜','','small')+ib('orbit','360','自由查看 · 拖动旋转，滚轮缩放，Shift + 滚轮升降','','small')}
            ${ib('guide','grid_3x3','辅助线、取景比例和背景','','small')}
            ${ib('expandView','open_in_full','放大预览','','small')}</div></div>
          <div class="view-label"><span id="fov-label"></span><button type="button" id="preview-budget" data-act="performance" title="预览性能设置">预览</button><span id="view-mode">构图预览</span></div>
          <div id="stage-notice" hidden></div><div id="scene-loading"><div class="spinner"></div><span>正在加载三维预览</span></div>
        </div>
        <div class="transport">
           <div class="time-track"><div class="ticks"></div><div class="keys"></div><input aria-label="预览帧" id="scrub" type="range" min="0" max="240" value="0" step="1"><div class="playhead"></div></div>
           <div class="between"><div class="row gap4">
            ${ib('prev','skip_previous','上一关键帧','','small')}
            ${ib('play','play_arrow','播放 / 暂停 · 空格','','primary')}
            ${ib('next','skip_next','下一关键帧','','small')}
            <span class="timecode"><input id="frame" type="number" value="0" min="0" aria-label="跳转帧"> <span class="subtle">/ <span id="end">0</span> 帧</span></span></div>
            <div class="row gap4"><span id="time-label" class="timecode subtle"></span>${has('audio')?ib('audioFollow','volume_off','随预览播放项目 WAV','','small'):''}
            <button data-act="speed" class="play-speed" title="预览速度">${rate}×</button>
            ${ib('frameBack','chevron_left','上一帧 · ←','','small frame-step')+ib('frameForward','chevron_right','下一帧 · →','','small frame-step')}</div></div>
        </div>
    </div>`;
}
const divided=()=>compare==='split'||compare==='reference';
async function compareView(v){
    if(v==='reference'&&!stage.refActor){
        play(false);
        const id=S.serial;
        const other=await busy('正在加载原角色与原动作',async()=>{
            const name=await call('mesh',{target:S.p.paths.source,...renderOptions(),quality:stage.quality});
            if(id!==S.serial)return null;
            return stage.reference(name);
        },true);
        if(!other||id!==S.serial)return;
        if(other.data.lost)notice('参考模型有 '+other.data.lost+' 张贴图无法读取，仅供轮廓取景。','warn');
    }
    if(v!=='reference'&&stage.refActor)stage.dropReference();
    orbit=false;compare=v;compareBar();seek(frame);
}
function compareBar(){
    const ref=has('source')&&has('camera')&&has('target');
    if(!ref&&compare==='reference')compare='after';
    const modes=[['before',S.p.fit.kind==='motion'?'原动作':'原镜头'],['split','对比','compare','同一目标角色，左侧为调整前，右侧为调整后'],['after','适配后']];
    if(ref)modes.push(['reference','原角色','person_search','左侧为原角色与原镜头，右侧为目标角色与适配后镜头']);
    $('#compare').innerHTML=seg('compare',orbit?'orbit':compare,modes,'small glass');
    $('#wipe').hidden=!divided()||orbit;
    $('#wipe').style.left=(stage.split*100)+'%';
    $('[data-act="orbit"]').classList.toggle('selected',orbit);
    $('#viewport').classList.toggle('orbiting',orbit);
    $('#view-mode').textContent=orbit?'自由查看 · 拖动旋转':compare==='reference'?'左侧原角色 · 右侧目标角色':compare==='split'?'左侧原始 · 右侧适配后':S.p.fit.kind==='motion'?'动作预览':'构图预览';
    stage.compare=compare;stage.orbit=orbit;
}
function fitArea(render=true){
    if(!live()||!$('#stage'))return;
    const panel=$('#stage'),box=$('#viewport');
    const [w,h]=S.p.view.aspect.split(':').map(Number),ratio=w/h;
    const maxW=panel.clientWidth,maxH=panel.clientHeight;
    const width=Math.min(maxW,maxH*ratio);
    Object.assign(box.style,{width:Math.round(width)+'px',height:Math.round(width/ratio)+'px'});
    box.dataset.guide=S.p.view.guide;
    panel.dataset.back=S.p.view.back;
    stage.noShadow=!S.p.view.shadow;if(render)stage.requestDraw();
}
function tracks(){
    keys=stage.frameKeys();
    const skip=Math.max(1,Math.ceil(keys.length/110));
    const marks=keys.filter((_,i)=>i%skip===0).map(t=>`<b style="left:${100*t/Math.max(1,end)}%"></b>`);
    const cuts=(stats?.shots||[]).slice(1,300).map(t=>`<i style="left:${100*t.start/Math.max(1,end)}%"></i>`);
    $('.time-track .keys').innerHTML=marks.join('')+cuts.join('');
    $('#end').textContent=fmt(end);$('#scrub').max=Math.max(end,1);$('#frame').max=end;
    for(const el of $$('.transport button,.transport input'))el.disabled=!end;
}
function seek(value,force=true){
    if(!live()||!$('#scrub'))return;
    const sample=clamp(force?Math.round(value||0):value,0,end||0);
    if(!force&&sample===stage.frame)return;
    const n=Math.floor(sample);
    const changed=n!==frame;
    stage.frame=sample;
    stage.draw();
    // Draw subframes without serializing projects or updating inputs at 120 Hz.
    if(!force&&!changed)return;
    frame=n;S.p.view.frame=n;autosave();
    $('#scrub').value=n;$('#frame').value=n;
    $('.time-track').style.setProperty('--at',(100*n/Math.max(1,end))+'%');
    $('#time-label').textContent=sec(n/30);
    const c=stage.current;
    $('#fov-label').textContent=c?S.p.view.aspect+'   ·   '+Math.round(c.fov)+'°'+(c.ortho?'  正交':''):S.p.view.aspect;
}
function play(on){
    cancelAnimationFrame(timer);
    playing=on&&end>0&&live();stage.playback(playing);
    const b=$('[data-act="play"]');if(b)b.innerHTML=ic(playing?'pause':'play_arrow',24,true);
    if(music)music.pause();
    masterAudio=false;
    if(!playing){stage.frame=frame;return}
    if(frame>=end)seek(0);
    let start=performance.now(),from=frame;
    const clock=new PreviewClock(S.cfg.frameCap);
    if(music&&(!isFinite(music.duration)||from/30<music.duration)){
        const player=music;
        player.currentTime=from/30;player.playbackRate=rate;
        masterAudio=true;
        player.play().catch(e=>{if(player===music&&e.name!=='AbortError'){masterAudio=false;notice('音乐暂时不能播放，继续无声预览。','warn')}});
    }
    function tick(t){
        if(!playing||!live())return;
        if($('#modal').open||document.hidden){play(false);return}
        if(masterAudio&&music?.ended){from=Math.round(music.duration*30);start=t;masterAudio=false}
        const source=masterAudio&&music?music.currentTime*30:from+Math.max(0,t-start)*.03*rate;
        if(source>=end+1){play(false);seek(end);return}
        const f=clock.sample(t,source);
        if(f!==null&&Math.min(f,end)!==stage.frame){
            stage.measure(t,clock.cap>30?Math.min(clock.refresh,clock.cap):Math.min(clock.cap,30*rate));
            seek(f,false);
        }
        timer=requestAnimationFrame(tick);
    }
    timer=requestAnimationFrame(tick);
}
function message(txt='',warn=false){
    const el=$('#stage-notice');if(!el)return;
    el.innerHTML=txt?note(txt,warn?'warn':'','info'):'';
    el.hidden=!txt;
}
function wire(){
    $('#scrub').oninput=e=>{play(false);seek(+e.target.value)};
    $('#frame').onchange=e=>{play(false);seek(+e.target.value)};
    $('#frame').onkeydown=e=>{if(e.key==='Enter')e.target.blur()};
    $('#viewport').onpointerdown=e=>{
        if(e.button!==0||!orbit&&!divided())return;
        const box=e.currentTarget;box.setPointerCapture(e.pointerId);
        let px=e.clientX,py=e.clientY;
        box.onpointermove=ev=>{
            if(orbit)stage.drag(ev.clientX-px,ev.clientY-py);
            else{
                const r=box.getBoundingClientRect();stage.split=clamp((ev.clientX-r.x)/r.width,.02,.98);
                $('#wipe').style.left=stage.split*100+'%';stage.requestDraw();
            }
            px=ev.clientX;py=ev.clientY;
        };
        box.onlostpointercapture=()=>box.onpointermove=null;
    };
    $('#viewport').onwheel=e=>{if(orbit){e.preventDefault();stage.wheel(e.deltaY,e.shiftKey)}};
    $('#viewport').ondblclick=()=>{if(orbit){stage.reset();stage.draw()}};
    viewObserver=new ResizeObserver(fitArea);viewObserver.observe($('#stage'));fitArea();
}
async function redraw(temp=null){
    if(!live()||!$('#stage'))return;
    clearTimeout(debounceTimer);const token=++request;play(false);
    const check=()=>live()&&token===request&&$('#scene-loading');
    const args={...S.payload(),...renderOptions()};if(temp)Object.assign(args.params,temp);
    if(!args.target){
        $('#scene-loading').hidden=true;
        stage.clear();message();end=0;stats=null;physicsInfo='';tracks();seek(0);updateStats();
        $('#stage .empty')?.remove();
        $('#stage').insertAdjacentHTML('beforeend',empty('view_in_ar','添加目标角色','拖入 PMX、动作和镜头，开始校准构图。',btn('pick','选择模型','add','primary','','target')+btn('sample','打开示例','toys','ghost')));
        return;
    }
    if(!stage.actor||!stage.model||stage.model!==stage.state?.model||!$('#viewport canvas'))$('#scene-loading').hidden=false;
    let data;
    try{
        // Probe GL before scheduling a potentially large mesh. A missing WebGL 2
        // context automatically uses the same camera with the CPU joint view.
        try{stage.init(args.quality)}
        catch(e){if(!S.noGL)throw e;Object.assign(args,renderOptions());setBudget()}
        try{data=await call('preview',args)}
        catch(e){
            if(!check())return;
            if(args.quality==='skeleton'||!/(过大|过多|内存)/.test(e.message))throw e;
            data=await call('preview',{...args,quality:'skeleton',deferTextures:false});
            args.quality='skeleton';
            notice('模型超出三维预览预算，已切换为骨架。','warn');
        }
        if(!check())return;
        stats=data.stats;physicsInfo=data.physicsInfo||'';updateStats();
        stage.pixel=S.cfg.sharp;stage.static=false;
        stage.mount($('#viewport'),orbit,args.quality);
        const ok=await stage.load(data);if(!ok||!check())return;
        confirmed=data.stats?args.params:null;
        stage.liveShift=null;
        if(dragging)shift(dragging.key,dragging.v);
        end=data.end||0;
        if(compare==='reference'&&!stage.refActor)compare='after';
        compareBar();tracks();fitArea(false);seek(frame);
        if(data.error)message(data.error,true);
        else if(stage.actor.data.lost)message(stage.actor.data.lost+' 张贴图无法预览，请到贴图整理检查。',true);
        else if(!data.after&&!orbit)message('未加入镜头，当前显示默认取景。');
        else message();
    }catch(e){
        if(!check())return;
        if(!data){stats=null;physicsInfo='';updateStats()}
        confirmed=dragging=stage.liveShift=null;
        stage.clear();message('预览受限 · '+e.message+'。仍可尝试直接导出。',true);end=0;tracks();
    }finally{if(check())$('#scene-loading').hidden=true}
}
let debounceTimer,inPreview=false,latest=null;
async function drain(){
    if(inPreview||!latest||!live())return;
    const next=latest;latest=null;inPreview=true;
    try{await redraw(next.temp)}
    finally{inPreview=false;if(latest&&live())drain()}
}
function schedule(temp,ms=120){
    clearTimeout(debounceTimer);latest=null;
    debounceTimer=setTimeout(()=>{latest={temp};drain()},ms);
}
const quick=k=>/^fit\.(zoom|dx|dy|dz|fov|roll|fade|from|to)$/.test(k)&&!S.p.fit.simplify;
export async function mount(page,serial){
    current=serial;frame=S.p.view.frame||0;stats=null;physicsInfo='';end=0;orbit=false;
    $('#main').innerHTML=`<div class="heading"><div class="min0"><h1>镜头适配</h1><div id="fit-summary" class="row"></div></div>
        <div class="row">${S.models()}${btn('audit','构图巡检','troubleshoot','tonal', '按帧对照参考角色与目标的构图')}${btn('batch','批量适配','layers','outline','','fit')}</div></div>
        <div class="split"><div id="fit-left">${sceneMarkup()}<section id="asset-panel" class="card">
          ${section('项目素材','',btn('assets','管理素材','folder_open','text sm'))}
          <div class="assets-grid">${['target','source','motion','camera'].map(k=>asset(k,true)).join('')}</div>
        </section></div>
        <aside id="params" class="card panel"></aside></div>`;
    controls();compareBar();wire();tracks();await redraw();
}
export function unmount(){
    ++request;clearTimeout(debounceTimer);latest=null;confirmed=dragging=stage.liveShift=null;play(false);disconnectAudio();current=-1;
    viewObserver?.disconnect();stage.detach();if(compare==='reference')compare='after';expanded=false;document.body.classList.remove('theater-open');
}
function reset(p){
    S.remember();Object.assign(S.p.fit,p);S.mark();controls();redraw();
}
function expand(){
    expanded=!expanded;
    document.body.classList.toggle('theater-open',expanded);
    $('#theater').classList.toggle('expanded',expanded);
    const b=$('[data-act=expandView]');b.innerHTML=ic(expanded?'close_fullscreen':'open_in_full',20);
    b.title=expanded?'退出放大 · Esc':'放大预览';fitArea();
}
function guideDialog(){
    const v=S.p.view;
    modal('取景辅助',`<div class="stack">
        ${select('view.aspect','画面比例',v.aspect,['16:9','4:3','1:1','9:16','2.35:1'])}
        ${select('view.guide','构图辅助线',v.guide,[['none','关闭'],['thirds','三分线'],['safe','安全框 · 90% 与 80%'],['cross','中心十字']])}
        ${select('view.back','预览背景',v.back,[['studio','柔光影棚'],['light','浅灰'],['dark','深灰'],['green','色键绿']])}
        ${toggle('view.shadow','地面柔影',v.shadow)}
        ${note('画面比例用于分镜横向微调和构图巡检，不改变 MMD 分辨率。背景和辅助线不会导出。预览近似骨骼、IK 与表情，不含 MME、衣发与刚体物理。')}
        </div>`,btn('close','完成','','primary'),'','grid_3x3');
}
export async function act(a,v){
    switch(a){
        case 'play':play(!playing);break;
        case 'audioFollow':await audioFollow();break;
        case 'myPresets':showPresets();break;
        case 'savePreset':savePreset();break;
        case 'dropPreset':removePreset(+v);break;
        case 'applyPreset':reset(usePreset(+v));break;
        case 'prev':play(false);seek(keys.filter(f=>f<frame).at(-1)||0);break;
        case 'next':play(false);seek(keys.find(f=>f>frame)??end);break;
        case 'speed':rate=({1:1.5,1.5:2,2:.25,.25:.5,.5:1})[rate]||1;$('.play-speed').textContent=rate+'×';if(playing)play(true);break;
        case 'frameBack':case 'frameForward':play(false);seek(frame+(a==='frameBack'?-1:1));break;
        case 'compare':await compareView(v);break;
        case 'orbit':orbit=!orbit;stage.reset();compareBar();seek(frame);break;
        case 'expandView':expand();break;
        case 'guide':guideDialog();break;
        case 'modeTab':advanced=v==='adv';controls();break;
        case 'kind':reset({kind:v});break;
        case 'rangeAt':reset({[v]:frame});break;
        case 'resetFit':reset({...defaults().fit,to:end||240});break;
        case 'preset':reset(presets[v]);break;
        case 'shots':play(false);shotList(stats,frame);break;
        case 'shotEdit':play(false);shotEdit(stats,+v);break;
        case 'shotHere':play(false);shotEdit(stats,stats?.sourceShots?.findIndex(s=>s.start<=frame&&s.end>=frame));break;
        case 'saveShot':case 'clearShot':case 'clearShots':{
            const r=applyShot(a,+v,stats);stage.dropReference();compare='after';orbit=false;
            if(r!=null)frame=r;
            controls();await redraw();break;
        }
        case 'audit':play(false);await auditDialog();break;
        case 'auditExport':close();await runExport('exportAudit',S.payload(),'构图巡检已导出');break;
        case 'adoptLock':close();stage.dropReference();advanced=true;compare='after';orbit=false;reset({mode:2,lock:.75,lockMax:.10});break;
        case 'seek':close();play(false);seek(+v);break;
        case 'fitExport':{
            play(false);
            await runExport('exportFit',S.payload(),'适配完成',r=>`<div class="stack tight">${note((r.stats.kind!=='motion'?'在 MMD 的相机模式加载镜头.vmd。':'')+(r.stats.kind!=='camera'?'选中目标模型后加载动作.vmd。':''),'purple','tips_and_updates')}${r.stats.notes.map(t=>note(t,'warn')).join('')}</div>`);
            break;
        }
    }
}
export function key(e){
    if(e.key==='Escape'&&expanded)expand();
    if(e.code==='Space'&&!e.repeat){e.preventDefault();play(!playing)}
    if(['ArrowLeft','ArrowRight'].includes(e.key)){
        e.preventDefault();play(false);seek(frame+(e.key==='ArrowLeft'?-1:1)*(e.shiftKey?10:1));
    }
}
export function change(k,v){
    if(k.startsWith('view.')){fitArea();seek(frame);if(k==='view.aspect')redraw();return}
    if(!k.startsWith('fit.'))return;
    dragging=null;
    if(['fit.mode','fit.collision','fit.range','fit.simplify','fit.physics'].includes(k)){
        const y=$('.panel-body').scrollTop;controls();$('.panel-body').scrollTop=y;
    }
    schedule(null,quick(k)?8:55);
}
// A uniform shift or distance multiplier commutes with VMD interpolation.
// During a drag only the current sampled camera needs to change. On release
// request a complete result (including cut detection and validation) as usual.
function shift(key,v){
    const cfg=S.p.fit,was=confirmed;
    if(!was||!stage.after||!stage.actor||!Number.isFinite(v)||!['fit.zoom','fit.dy'].includes(key))return false;
    if([cfg,was].some(p=>p.range||p.shots?.length||p.kind==='motion'||p.mode===2&&p.simplify))return false;
    const zoom=key==='fit.zoom'?v:cfg.zoom;
    const y=key==='fit.dy'?v:cfg.dy;
    stage.liveShift={zoom:zoom/was.zoom,y:y-was.dy};
    stage.requestDraw();
    return true;
}
export function liveInput(key,v,t){
    if(!key.startsWith('fit.')||t.type!=='range')return;
    if(shift(key,v)){
        if(playing)play(false);
        dragging={key,v};return;
    }
    schedule({[key.slice(4)]:v},quick(key)?28:140);
}
export function endLive(){
    if(!dragging&&!stage.liveShift)return;
    dragging=null;
    if(confirmed&&stage.liveShift&&confirmed.zoom===S.p.fit.zoom&&confirmed.dy===S.p.fit.dy){
        stage.liveShift=null;stage.requestDraw();
    }
}
export {liveInput as live};
