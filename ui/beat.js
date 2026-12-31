import {$,$$,esc,ic,ib,btn,pill,section,heading,empty,field,num,select,toggle,slider,seg,note,notice,fail,S,call,meta,fmt,base,sec,pick,runExport,clamp,cache,asset} from './common.js';
let serial=0,analysis=null,grid=null,mode='grid',audio=null,taps=[],timer=0,raf=0,run=0,position=0,watch=null;
const current=()=>serial===S.serial&&S.page==='beat';
const args=()=>({...S.p.beat,path:S.p.paths.audio});
const duration=()=>analysis?.seconds??S.p.beat.seconds;
document.addEventListener('palettechange',()=>{if(current())waveform()});
function waveform(){
    const host=$('#wave-plot');if(!host||!current())return;
    const canvas=$('#wave'),px=Math.min(devicePixelRatio,2);
    const width=host.clientWidth,height=host.clientHeight;
    canvas.width=width*px;canvas.height=height*px;
    const c=canvas.getContext('2d');c.scale(px,px);
    const style=getComputedStyle(host),color=k=>style.getPropertyValue('--'+k).trim();
    const w=analysis?.wave||[],scale=Math.max(24,...w);
    const d=duration()||1;
    c.fillStyle=color('line');c.fillRect(0,height*.5,width,1);
    c.lineWidth=1.9;c.strokeStyle=color('primary');c.lineCap='round';
    if(w.length){
        c.beginPath();
        for(let x=1;x<width;x+=3){
            const a=Math.floor(x*w.length/width),b=Math.max(a+1,Math.floor((x+3)*w.length/width));
            const h=Math.max(1,Math.max(...w.slice(a,b))/scale*height*.36);
            c.moveTo(x,height*.5-h);c.lineTo(x,height*.5+h);
        }
        c.stroke();
    }
    const a=S.p.beat,dt=60/a.bpm/a.div;
    if(!isFinite(dt)||dt<=0||a.bpm>400||a.div>8)return;
    const min=Math.max(0,Math.ceil(-a.offset*.001/dt));
    const max=Math.ceil((d-a.offset*.001)/dt);
    const step=Math.max(1,Math.ceil((max-min)/(width/5||1)));
    const draw=(i,major)=>{
        const t=i*dt+a.offset*.001,x=t/d*width;
        if(!isFinite(x))return;
        c.fillStyle=color(major?'green':'muted');c.globalAlpha=major?.73:.28;
        c.fillRect(Math.round(x),major?7:20,major?1.5:1,height-(major?14:40));
        c.globalAlpha=1;
    };
    if(step===1)for(let i=min;i<max;i++)if(i%(a.beats*a.div)!==0)draw(i,false);
    const stride=a.beats*a.div;
    if(stride<1||max-min>400000)return;
    const multiplier=Math.max(1,Math.ceil((max-min)/(stride*width/20||1)));
    for(let i=Math.ceil(min/stride)*stride;i<max;i+=stride*multiplier)draw(i,true);
    if(!w.length){c.fillStyle=color('muted');c.textAlign='center';c.font='13px "Microsoft YaHei UI"';c.fillText('手动节拍网格',width/2,height/2-12)}
}
function updateTime(t,write=false){
    position=clamp(t,0,duration());
    if(write&&audio&&audio.readyState>0)audio.currentTime=position;
    if(!$('#wave-pointer'))return;
    $('#wave-pointer').style.left=(100*position/duration())+'%';
    $('#beat-now').textContent=sec(position)+'   ·   '+fmt(Math.round(30*position))+' 帧';
}
function tick(){
    cancelAnimationFrame(raf);
    if(!current()||!audio)return;
    updateTime(audio.currentTime);
    if(!audio.paused)raf=requestAnimationFrame(tick);
    const b=$('[data-act=listen]');if(b)b.innerHTML=ic(audio.paused?'play_arrow':'pause',23,true);
}
function player(){
    const file=S.p.paths.audio,info=analysis;
    return `<section class="card beat-player">
        <div class="between"><div class="min0 grow"><h2 class="clip" title="${esc(file)}">${esc(file?base(file):'手动节拍网格')}</h2><p>${info?fmt(info.rate)+' Hz · '+info.bits+' 位 · '+info.channels+' 声道 · '+sec(info.seconds):'可直接指定时长和速度，或加入 PCM WAV 分析波形。'}</p></div>
          ${info?ib('remove','close','移除当前音频','audio','small'):''}</div>
        <div id="wave-plot" title="点击波形定位"><canvas id="wave"></canvas><div id="wave-pointer"></div></div>
        <div class="between wrap"><div class="row">${info?ib('listen','play_arrow','播放 / 暂停','','primary'):''}<span id="beat-now" class="mono"></span></div>
        <div class="row">${btn('setOffset','此处为首拍','flag','ghost sm')+btn('tap','敲击测速','touch_app','tonal sm','连续敲击至少四次')}</div></div>
      </section>`;
}
function options(){
    const a=S.p.beat,o=S.p.lips,g=mode==='grid';
    const names=S.meta[S.p.paths.target]?.info?.morphs||0;
    $('#beat-tools').innerHTML=`<div class="panel-head">${seg('beatSide',mode,[['grid','节拍参数','grid_4x4'],['mouth','音量口型','record_voice_over']],'full')}</div>
       <div class="panel-body stack">${g?`
       ${analysis?`<div class="tempo-suggestion"><div class="between"><span>自动估计</span>${analysis.bpm?btn('adopt','采用','check','text sm'):''}</div>
          <strong>${analysis.bpm?fmt(analysis.bpm)+' BPM':'未检测到稳定节拍'}</strong><small>${analysis.bpm?'起拍约 '+analysis.offset+' ms · 周期相关度 '+fmt(analysis.confidence):'可手填 BPM，或随音乐敲击测速。'}</small></div>`:
         num('beat.seconds','时长 · 秒',a.seconds,.1,3600,.1)}
       ${num('beat.bpm','节拍速度 · BPM',a.bpm,20,400,.01)}
       ${num('beat.offset','首拍位置 · 毫秒',a.offset,-3600000,3600000,1,'允许负值，位于时间零点之前的标记不导出。')}
       <div class="grid2">${num('beat.beats','每小节拍数',a.beats,1,32)+select('beat.div','每拍细分',a.div,[[1,'不细分'],[2,'二等分'],[3,'三连音'],[4,'四等分'],[6,'六等分'],[8,'八等分']])}</div>
       ${note('按恒定速度计算，默认每秒 30 帧。估计可能出现倍速或半速误差，建议试听并核对后段重拍。','purple','tips_and_updates')}
       `:`
       ${field('lips.morph','开口表情名',o.morph,'maxlength="32" list="mouthNames"','text','优先使用单独人声。此处按音量控制开合，不识别音素。')}
       <datalist id="mouthNames"></datalist>
       ${slider('lips.gain','开口强度',o.gain,0,3,.01,'×')+slider('lips.gate','噪声门',o.gate,0,.95,.01,'')}
       <div class="grid2">${num('lips.step','采样间隔 · 帧',o.step,1,12)+num('lips.shift','偏移 · 帧',o.shift,-900,900)}</div>
       ${num('lips.smooth','平滑半径 · 10 毫秒',o.smooth,0,20)}
       ${note('仅导出音量驱动的表情 VMD，源 WAV 不会被修改。建议先检查模型表情名称和原动作口型。')}
       `}</div>
       <div class="panel-foot">${ib('selectOut','folder_open','选择导出文件夹')+btn(g?'writeGrid':'writeLips',g?'导出节拍表':'导出口型 VMD','file_export','primary large','','',!g&&!analysis?'disabled':'')}</div>`;
    if(!g&&names)call('map',{target:S.p.paths.target}).then(mp=>{
        if(current()&&$('#mouthNames'))$('#mouthNames').innerHTML=mp.morph.defs.filter(t=>t.ok).map(t=>`<option value="${esc(t.name)}"></option>`).join('');
    }).catch(()=>{});
}
async function gridTable(){
    const n=++run;
    waveform();updateTime(position);
    try{
        const r=await call('grid',args());if(!current()||n!==run)return;grid=r;
        $('#beat-list').innerHTML=`<div class="table-head">${section('逐拍定位','graphic_eq',pill(fmt(r.count)+' 个标记','purple'))}</div>
          <div class="data-scroll"><table class="data-table beat-table"><thead><tr><th>小节</th><th>拍 / 细分</th><th>时间</th><th>MMD 帧</th><th>偏差 · ms</th></tr></thead><tbody>
          ${r.rows.map(([bar,beat,sub,sec_,frame,drift],i)=>`<tr class="${beat===1&&sub===1?'downbeat':''}" data-index="${i}"><td>${bar}</td><td>${beat} / ${sub}</td><td>${sec(sec_,3)}</td><td><strong>${fmt(frame)}</strong></td><td>${fmt(drift)}</td></tr>`).join('')}</tbody></table></div>
          <div class="data-foot">${r.count>500?'预览前 500 条 · 导出包含全部标记':'点击表格可定位到对应拍点'}${r.repeats?' · 同帧标记 '+fmt(r.repeats)+' 个':''}</div>`;
        $('#beat-list tbody').onclick=e=>{const tr=e.target.closest('tr');if(tr)updateTime(r.rows[+tr.dataset.index][3],true)};
    }catch(e){if(n===run&&current())$('#beat-list').innerHTML=note(e.message,'warn','warning')}
}
function apply(p){
    S.remember();Object.assign(S.p.beat,p,{manual:true});S.mark();options();gridTable();
}
export async function mount(page,n){
    serial=n;analysis=null;position=0;taps=[];
    const path=S.p.paths.audio;
    if(path){
        $('#main').innerHTML=`<div class="card page-empty">${empty('graphic_eq','正在分析音频',base(path),btn('cancelWave','停止分析','stop','tonal'))}</div>`;
        const r=await call('audio',{path});if(n!==S.serial)return;
        analysis=r;
        if(!S.p.beat.manual&&r.bpm){S.p.beat.bpm=r.bpm;S.p.beat.offset=r.offset}
        audio=new Audio();audio.preload='auto';audio.src=cache(r.audio);
        audio.onplay=audio.onpause=audio.onended=tick;
        audio.onerror=()=>{if(current()&&audio?.src)notice('无法载入试听文件，仍可导出节拍。','warn')};
    }else mode='grid';
    $('#main').innerHTML=heading('节拍标记','WAV 波形与 30 fps 时间定位',btn('pick',path?'更换 WAV':'导入 WAV','audio_file','outline','','audio'))+
        `<div class="split"><div class="tools-left">${player()}<div class="card data-panel" id="beat-list"></div></div><aside class="card panel" id="beat-tools"></aside></div>`;
    options();const el=$('#wave-plot');
    el.onpointerdown=e=>{if(e.button!==0)return;el.setPointerCapture(e.pointerId);
        el.onpointermove=f=>{const r=el.getBoundingClientRect();updateTime((f.clientX-r.x)/r.width*duration(),true)};el.onpointermove(e);
    };
    el.onlostpointercapture=()=>el.onpointermove=null;
    watch=new ResizeObserver(waveform);watch.observe(el);
    await gridTable();
}
function tap(){
    const t=performance.now();
    if(t-taps.at(-1)>2300)taps=[];
    taps.push(t);taps=taps.slice(-12);
    const b=$('[data-act=tap]');
    if(taps.length<4)b.textContent='再敲 '+(4-taps.length)+' 次';
    else{
        const diffs=taps.slice(1).map((time,i)=>time-taps[i]).sort((a,b)=>a-b);
        const bpm=Math.round(6000000/diffs[Math.floor(diffs.length/2)])/100;
        if(bpm>=20&&bpm<=400){apply({bpm});b.textContent=fmt(bpm)+' BPM'}else{taps=[];b.textContent='敲击测速'}
    }
    clearTimeout(timer);timer=setTimeout(()=>{if(current()){taps=[];b.textContent='敲击测速'}},2300);
}
export async function act(a,v){
    switch(a){
        case 'cancelWave':await call('native.cancel');break;
        case 'beatSide':mode=v;options();break;
        case 'listen':if(audio)audio.paused?await audio.play():audio.pause();break;
        case 'tap':tap();break;
        case 'setOffset':apply({offset:Math.round(position*1000)});break;
        case 'adopt':if(analysis?.bpm)apply({bpm:analysis.bpm,offset:analysis.offset});break;
        case 'writeGrid':await runExport('exportGrid',args(),'节拍表已导出',r=>note('共 '+fmt(r.count)+' 个标记，'+fmt(r.repeats)+' 个同帧标记。CSV 含毫秒取整偏差。','good'));break;
        case 'writeLips':await runExport('lips',{...S.p.lips,path:S.p.paths.audio},'音量口型已生成',r=>note('共 '+fmt(r.count)+' 个关键帧。只反映声音强弱，请结合人声复核。','purple'));break;
    }
}
export function key(e){if(e.code==='Space'&&audio&&!e.repeat&&e.target.tagName!=='BUTTON'){e.preventDefault();act('listen').catch(fail)}}
export function change(k){if(k.startsWith('beat.')){S.p.beat.manual=true;gridTable()}}
export function unmount(){
    ++run;serial=0;cancelAnimationFrame(raf);clearTimeout(timer);watch?.disconnect();
    if(audio){audio.onerror=audio.onplay=audio.onpause=audio.onended=null;audio.pause();audio.removeAttribute('src');audio.load();audio=null}
}
