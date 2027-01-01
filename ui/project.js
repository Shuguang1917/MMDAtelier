import {$,$$,esc,ic,btn,ib,pill,note,base,dir,stem,fmt,field,toggle,select,seg,asset,modal,close,busy,notice,fail,store,load,call,native,choose,pick,explore,roles,roleNames,S,output,rememberResult,debounce} from './common.js';

export function defaults(){
    return {
        name:'未命名项目',demo:false,models:[],paths:{target:'',source:'',motion:'',camera:'',audio:''},
        fit:{kind:'camera',mode:1,mix:1,focus:'auto',zoom:1,dx:0,dy:0,dz:0,roll:0,fov:0,smooth:2,range:false,from:0,to:240,fade:3,
            shots:[],lock:0,lockMax:.12,simplify:false,tolerance:.5,
            stride:1,vertical:1,ground:0,physics:false,physicsSteps:2,physicsWarmup:6,physicsGravity:9.8,physicsFloor:true,collision:true,hands:true,refine:true,limit:22,passes:12,margin:0,ref:15.5},
        time:{start:0,end:'',offset:0,speed:1,zero:true,mirror:false,gain:1,clamp:true,conflict:'last',threshold:1,tracks:['bone','morph','camera','light','shadow','ik'],path:'',paired:false,cutAudio:false},
        overlay:{extra:'',offset:0,gain:1,policy:'extra'},
        material:{tag:true,prefix:'',bundle:false},
        edits:{},tex:{edge:0,skipUnused:true,dedup:true,hash:true,search:''},
        changes:{bone:{},morph:{}},map:{only:false,stamp:false},blink:{name:'まばたき',start:0,end:1800,lo:65,hi:150,close:2,hold:1,open:3,power:1,seed:42},
        beat:{bpm:120,offset:0,seconds:60,beats:4,div:1,manual:false},lips:{gain:.9,gate:.1,step:2,shift:0,smooth:2,morph:'あ'},
        view:{aspect:'16:9',guide:'none',frame:0,shadow:true,back:'studio'}
    };
}
const isFile=(path,ext)=>typeof path==='string'&&/^[a-zA-Z]:[\\/]/.test(path)&&path.length<8000&&path.toLowerCase().endsWith('.'+ext);
const blankRecord=()=>Object.create(null);
export function normalize(input){
    const p=defaults();
    if(!input||typeof input!=='object')throw new Error('项目数据无效');
    p.name=typeof input.name==='string'&&input.name.trim()?input.name.trim().slice(0,80):p.name;
    p.demo=!!input.demo;
    for(const [k,v] of Object.entries(p)){
        if(['paths','models','edits','changes','demo','name'].includes(k))continue;
        for(const [key,def] of Object.entries(v)){
            const value=input[k]?.[key];
            if(k==='time'&&key==='end'){if(Number.isInteger(value)&&value>=0&&value<=4294967295)p[k][key]=value}
            else if(k==='time'&&key==='tracks'&&Array.isArray(value))p[k][key]=def.filter(t=>value.includes(t));
            else if(typeof def==='string'&&typeof value==='string')p[k][key]=value.slice(0,2048);
            else if(typeof def==='boolean'&&typeof value==='boolean'||typeof def==='number'&&Number.isFinite(value))p[k][key]=value;
        }
    }
    if(Array.isArray(input.fit?.shots))for(const a of input.fit.shots.slice(0,2048)){
        if(a&&['from','to','x','y','zoom','roll','fov'].every(k=>Number.isFinite(a[k])))p.fit.shots.push({from:a.from,to:a.to,x:a.x,y:a.y,zoom:a.zoom,roll:a.roll,fov:a.fov});
    }
    for(const k of roleNames)if(isFile(input.paths?.[k],roles[k][2]))p.paths[k]=input.paths[k];
    p.models=Array.isArray(input.models)?[...new Set(input.models.filter(v=>isFile(v,'pmx')))].slice(0,80):[];
    if(p.paths.target&&!p.models.includes(p.paths.target))p.models.unshift(p.paths.target);
    if(p.demo){
        p.paths={...p.paths,...S.boot.demo};p.models=[p.paths.target];
    }
    if(p.time.path&&!isFile(p.time.path,'vmd'))p.time.path='';
    if(p.overlay.extra&&!isFile(p.overlay.extra,'vmd'))p.overlay.extra='';
    if(p.tex.search&&!/^[a-z]:[\\/]/i.test(p.tex.search))p.tex.search='';
    for(const [sha,edits] of Object.entries(input.edits||{})){
        if(!/^[0-9a-f]{64}$/.test(sha))continue;
        const rows=blankRecord();
        for(const [id,r] of Object.entries(edits||{}))if(/^[0-9]{1,6}$/.test(id)&&typeof r?.cn==='string'&&typeof r?.group==='string')rows[id]={group:r.group.slice(0,40),cn:r.cn.slice(0,256)};
        p.edits[sha]=rows;
    }
    for(const k of ['bone','morph'])for(const [id,r] of Object.entries(input.changes?.[k]||{})){
        if(!/^[a-f0-9]{0,30}$/.test(id)||!r)continue;
        p.changes[k][id]={name:String(r.name||'').slice(0,64),skip:!!r.skip,gain:Number.isFinite(r.gain)?r.gain:1};
    }
    if(!['camera','both','motion'].includes(p.fit.kind))p.fit.kind='camera';
    if(![0,1,2].includes(p.fit.mode))p.fit.mode=1;
    if(!['auto','eyes','chest','waist'].includes(p.fit.focus))p.fit.focus='auto';
    if(!['none','thirds','safe','cross'].includes(p.view.guide))p.view.guide='none';
    if(!['16:9','4:3','1:1','9:16','2.35:1'].includes(p.view.aspect))p.view.aspect='16:9';
    if(!['studio','light','dark','green'].includes(p.view.back))p.view.back='studio';
    return p;
}
export const sample=()=>normalize({name:'Lumi · 示例工程',demo:true});
export const payload=()=>({...S.p.paths,params:{...S.p.fit,aspect:S.p.view.aspect},out:output()});
export const projectId=p=>String(p).toLocaleLowerCase();
export function remember(){
    const snap=JSON.stringify(S.p);
    if(S.undo.at(-1)!==snap)S.undo.push(snap);
    if(S.undo.length>32)S.undo.shift();
    S.redo=[];
}
export const autosave=debounce(()=>{if(!store('draft',{p:S.p,project:S.project,page:S.page}))notice('本地草稿空间不足，请按 Ctrl + S 保存项目','warn')},110);
export function mark(){
    autosave();S.paint();
}
export async function undo(forward=false){
    const [src,dst]=forward?[S.redo,S.undo]:[S.undo,S.redo];
    if(!src.length)return;
    dst.push(JSON.stringify(S.p));S.p=normalize(JSON.parse(src.pop()));
    close();await indexing();S.mark();S.go(S.page);
}
export function models(){
    return S.p.models.length<2?'':select('current','',S.p.paths.target,S.p.models.map((p,i)=>[p,(i+1)+' · '+base(p)]),'','aria-label="切换目标模型"').replace('class="field"','class="field model-select"');
}
export function recent(file){
    S.recent=[file,...S.recent.filter(f=>projectId(f)!==projectId(file))].slice(0,12);store('recent',S.recent);
}
export async function save(as=false){
    const name=S.p.name.replace(/[<>:"/\\|?*]/g,'_');
    const path=await native('save',{name,saveAs:as||!S.project,content:JSON.stringify({format:'MMDAtelier',schema:1,project:S.p},null,2)});
    if(path){S.project=path;recent(path);mark();close();notice('已保存 '+base(path),'','打开目录',()=>explore(dir(path)))}
}
export async function indexing(){
    const paths=[...new Set([...Object.values(S.p.paths),S.p.time.path].filter(Boolean))];
    if(paths.length)for(const f of await call('files',{paths}))S.meta[f.path]=f;
}
async function switchTo(p,path=''){
    close();
    if(S.p?.paths&&!S.p.demo)store('previous',{p:S.p,project:S.project,page:S.page});
    S.p=p;S.undo=[];S.redo=[];S.project=path;
    if(!path)await native('detach');
    await busy('正在读取项目素材',indexing,true);
    S.mark();S.go('fit');
}
export async function openProject(path){
    let file;
    try{file=JSON.parse(await native('read',{path}))}catch(e){await native('detach');throw new Error('项目读取失败 · '+e.message)}
    if(file?.format!=='MMDAtelier'||file?.schema!==1){await native('detach');throw new Error('该文件不是工坊项目或版本不兼容')}
    await switchTo(normalize(file.project),path);recent(path);
}
export async function selectTarget(file,refresh=true){
    if(!file)return;
    if(!S.meta[file]||S.meta[file].error)S.meta[file]=(await call('files',{paths:[file]}))[0];
    if(S.meta[file].error)throw new Error(S.meta[file].error);
    remember();S.p.paths.target=file;S.p.tex.search='';S.p.changes=defaults().changes;S.mark();
    if(refresh)S.go(S.page);
}
function setRole(k,f){
    const p=S.p;
    p.paths[k]=f?.path||'';
    if(k==='target'){
        if(f&&!p.models.includes(f.path))p.models.push(f.path);
        p.tex.search='';p.changes=defaults().changes;
    }else if(k==='motion'){
        p.changes=defaults().changes;
        if(f&&f.info?.end)p.blink.end=f.info.end;
    }else if(k==='audio'){p.beat.manual=false}
    if(k==='motion'||k==='camera'){
        p.time.path='';p.time.end='';p.time.start=0;p.view.frame=0;p.time.paired=false;p.time.cutAudio=false;
        if(k==='motion')p.overlay=defaults().overlay;
        if(k==='camera'){
            p.fit.shots=[];p.fit.from=0;p.fit.to=f?.info?.end||240;p.fit.range=false;
        }
    }
}
export async function assign(paths,role='',refresh=true){
    if(!paths?.length)return;
    const pr=paths.find(x=>/\.mmda$/i.test(x));
    if(pr)return openProject(pr);
    const valid=paths.filter(x=>/\.(pmx|wav|vmd)$/i.test(x));
    if(!valid.length)throw new Error('请选择 PMX、VMD、WAV 或 .mmda 项目');
    if(valid.length>80)throw new Error('一次最多加入 80 份素材');
    let list;
    if($('#modal').open)close();
    list=await busy('读取 '+valid.length+' 份素材',()=>call('files',{paths:valid}),true);
    let next={},issues=[],models=[];
    for(const f of list){
        S.meta[f.path]=f;
        if(f.error){issues.push(base(f.path)+' · '+f.error);continue}
        let k=role&&'.'+roles[role]?.[2]===f.ext?role:'';
        if(!k){
            if(f.ext==='.pmx')k='target';
            if(f.ext==='.wav')k='audio';
            if(f.ext==='.vmd')k=f.info.tracks.some(t=>['bone','morph','ik'].includes(t.id))?'motion':'camera';
        }
        if(k==='target')models.push(f.path);
        if(k==='camera'&&!f.info.tracks.some(t=>t.id==='camera'))issues.push(base(f.path)+' 没有相机帧，可在时间轴检查。');
        if(!next[k])next[k]=f;
        else if(k!=='target')issues.push(roles[k][0]+'只载入第一份 · '+base(next[k].path));
    }
    if(!Object.keys(next).length){modal('素材读取失败',issues.map(m=>note(m,'bad')).join(''));return}
    remember();
    const kept=S.p;
    if(S.p.demo&&Object.values(next).some(f=>!Object.values(S.boot.demo).includes(f.path))){
        S.p=defaults();S.project='';await native('detach');
        if(kept.demo)S.p.view={...kept.view,frame:0};
    }
    for(const [k,f] of Object.entries(next))setRole(k,f);
    S.p.models=[...new Set([...S.p.models,...models])];
    if(S.p.name==='未命名项目')S.p.name=stem(next.target?.path||next.motion?.path||next.camera?.path||Object.values(next)[0].path).slice(0,60);
    if(next.motion&&!S.p.paths.source&&S.cfg.autoSource&&next.motion.info.tracks.some(t=>t.id==='bone')){
        try{const r=await queryMatch();if(r.exact){const f=(await call('files',{paths:[r.exact]}))[0];if(!f.error){S.meta[f.path]=f;setRole('source',f);notice('已匹配参考模型 · '+f.info.name)}}}catch(e){issues.push('未匹配原角色 · '+e.message)}
    }
    S.mark();if(refresh)S.go(S.page);
    if(issues.length)modal('素材载入提示',`<div class="stack tight">${issues.map(t=>note(t,'warn','warning')).join('')}</div>`,btn('close','知道了','','primary'));
}
async function remove(k,file){
    remember();
    if(k==='target'){
        S.p.models=S.p.models.filter(f=>f!==(file||S.p.paths.target));
        if(!file||file===S.p.paths.target){
            let f=S.p.models[0]?S.meta[S.p.models[0]]:null;
            if(!f&&S.p.models.length){f=(await call('files',{paths:[S.p.models[0]]}))[0];S.meta[f.path]=f}
            setRole(k,f);
        }
    }else setRole(k,null);
    S.p.demo=false;
    S.mark();S.go(S.page);if($('#modal').open)assetsDialog();
}
export function assetsDialog(){
    const list=S.p.models.length>1?`<div class="stack tight"><h3>模型队列 ${S.p.models.length}</h3>${S.p.models.map((file,j)=>`<div class="list-entry"><button class="grow entry-btn" data-act="chooseModel" data-v="${j}" title="${esc(file)}">${ic(file===S.p.paths.target?'radio_button_checked':'radio_button_unchecked',19)}<span class="clip">${esc(base(file))}</span></button>${ib('removeModel','close','从队列移除',j,'small')}</div>`).join('')}</div>`:'';
    modal('项目素材',`<div class="stack tight">${roleNames.map(k=>asset(k)).join('')}${list}${note('“添加素材”支持同时选择多种格式。多份 PMX 将加入模型队列，可共享一套镜头参数。')}</div>`,
        btn('addModels','添加模型','add','outline')+btn('import','添加素材','file_upload','primary'),'wide','folder_open');
}
export function projectDialog(){
    const previous=load('previous',null);
    modal('项目',`<div class="stack">${field('projname','项目名称',S.p.name,'maxlength="80"')}<div class="grid2">
        ${btn('new','新建空白','add','ghost')}${btn('open','打开项目','folder_open','ghost')}
        ${btn('sample','打开示例','toys','ghost')}${btn('saveAs','另存为…','save_as','ghost')}</div>
        ${S.project?note(S.project,'','description'):note('当前工作自动保存在这台电脑。保存为 .mmda 方便下次打开，项目中只引用素材路径。')}
        ${previous?btn('recover','恢复上一份草稿 · '+(previous.p.name||'').slice(0,19),'restore','text'):''}
        ${S.recent.length?'<div class="stack tight"><h3>最近打开</h3>'+S.recent.map((file,j)=>`<button class="file-line" data-act="recent" data-v="${j}" title="${esc(file)}">${ic('draft',20)}<div class="min0"><strong class="clip">${esc(base(file))}</strong><small class="clip">${esc(dir(file))}</small></div></button>`).join('')+'</div>':''}
        </div>`,btn('close','关闭','','text')+btn('rename','应用名称','','tonal')+btn('save','保存项目','save','primary'),'wide','folder_special');
}
function rename(){
    const t=$('[data-key="projname"]')?.value.trim();if(t&&t!==S.p.name){remember();S.p.name=t;mark()}
}
export function historyDialog(){
    modal('导出记录',S.history.length?`<div class="stack tight">${S.history.map((r,i)=>`<button class="file-line" data-act="historyEntry" data-v="${i}" title="${esc(r.folder)}">${ic('folder_open')}<div class="min0 grow"><strong class="clip">${esc(r.title)} · ${esc(r.files.join('、'))}</strong><small class="clip">${esc(r.folder)}</small></div><small>${new Date(r.when).toLocaleDateString('zh-CN')}<br>${new Date(r.when).toLocaleTimeString('zh-CN',{hour12:false})}</small></button>`).join('')}</div>`:note('尚未导出文件。这里将保留最近 80 条记录，点击可打开对应文件夹。'),
        (S.history.length?btn('clearHistory','清空记录','','text'): '')+btn('close','完成','','tonal'),'wide','history');
}
let searchResult=null;
async function queryMatch(){
    const path=S.p.paths.motion;if(!path)throw new Error('先加入动作 VMD，才能读取原角色名');
    return busy('正在匹配本地模型',()=>call('find',{motion:path,library:S.cfg.library,defaults:S.cfg.roots}),true);
}
export function matchDialog(result=null,hint=''){
    searchResult=result;
    const motion=S.meta[S.p.paths.motion],name=result?.query||motion?.info?.name||'';
    const hits=result?.candidates||[];
    const caption=`<div class="section"><h3>${esc(name||'未读到原角色名')}</h3>${motion?btn('searchMatch','匹配本机','search','tonal sm'):btn('pick','加入动作','add','tonal sm','','motion')}</div>`;
    const rows=hits.map((f,i)=>`<button class="file-line" data-act="refChoice" data-v="${i}" title="${esc(f.path)}">${ic('person',20)}<div class="grow min0"><strong class="clip">${esc(f.name||base(f.path))}</strong><small class="clip">${esc(f.path)}</small></div>${pill(({100:'同名',95:'前缀',85:'别名',70:'相近',50:'可能'})[f.rank]||'导入',f.rank>=95?'good':'')}</button>`).join('');
    modal('识别原角色',`<div class="stack">${caption}${hint?note(hint,'warn'):''}
        ${result?`<div class="stack tight"><small>已找到 ${result.total} 个候选 · 点击使用为参考</small><div class="candidate-list">${rows||note('没有同名模型。可添加库、选择本地 PMX 或导入已获授权的参考模型。')}</div></div>`:''}
        <div class="row"><div class="grow"><h4>自定义模型库</h4><small class="path">${esc(S.cfg.library||'可选 · 在本地搜索 PMX')}</small></div>${ib('library','folder','选择模型文件夹')}${S.cfg.library?ib('clearLibrary','close','移除自定义目录'):''}</div>
        ${toggle('cfg.roots','搜索现有模型库',S.cfg.roots,S.boot.roots.join('、')||'已导入的参考库始终可用')}
        ${toggle('cfg.autoSource','导入动作后自动识别',S.cfg.autoSource,'仅在高匹配度且首选项唯一时填入，保留手选参考。')}
        <hr><h3>添加参考模型</h3>${field('link','PMX / ZIP 的 HTTPS 直链','','placeholder="https://…"','url','仅导入已获授权的模型。只读取包内 PMX 用于骨骼测量，文件上限 512 MB。')}
        <div class="row wrap">${btn('download','下载到参考库','download','tonal')}${btn('importRef','本地 ZIP / PMX','archive','outline')}${name?btn('searchWeb','搜索网页','open_in_new','text','在默认浏览器中搜索角色名',name):''}</div>
        </div>`,btn('close','关闭','','text')+btn('pick','直接选择 PMX','folder_open','primary','','source'),'wide','person_search');
}
export async function act(a,v){
    switch(a){
        case 'project':projectDialog();break;
        case 'assets':assetsDialog();break;
        case 'history':historyDialog();break;
        case 'historyEntry':await explore(S.history[+v].folder);break;
        case 'clearHistory':S.history=[];store('history',[]);historyDialog();break;
        case 'new':await switchTo(defaults());break;
        case 'sample':await switchTo(sample());break;
        case 'recover':{let p=load('previous');await switchTo(normalize(p.p));break}
        case 'recent':await openProject(S.recent[+v]);break;
        case 'save':case 'saveAs':rename();await save(a==='saveAs');break;
        case 'rename':rename();close();break;
        case 'pick':await assign(await pick(roles[v][2],'选择'+roles[v][0],v==='target',dir(S.p.paths[v])),v);break;
        case 'import':await assign(await pick('any','添加项目素材',true));break;
        case 'addModels':await assign(await pick('pmx','添加目标模型',true),'target');break;
        case 'open':await assign(await pick('project','打开工坊项目'));break;
        case 'remove':await remove(v);break;
        case 'removeModel':await remove('target',S.p.models[+v]);break;
        case 'chooseModel':close();await selectTarget(S.p.models[+v]);break;
        case 'undo':await undo();break;
        case 'redo':await undo(true);break;
        case 'match':matchDialog();break;
        case 'searchMatch':{
            close();
            try{matchDialog(await queryMatch())}catch(e){matchDialog(null,e.message)}break;
        }
        case 'searchWeb':await native('search',{name:v});break;
        case 'refChoice':await assign([searchResult.candidates[+v].path],'source');break;
        case 'library':case 'clearLibrary':{
            const path=a==='clearLibrary'?'':await choose(S.cfg.library,'选择要搜索的 PMX 模型库');
            if(path||a==='clearLibrary'){S.cfg.library=path;store('cfg',S.cfg);matchDialog()}break;
        }
        case 'importRef':case 'download':{
            const arg=a==='download'?{url:$('[data-key=link]').value.trim()}:{path:(await pick('ref','导入已有的参考 PMX 或 ZIP'))[0]};
            if(a==='download'&&!arg.url)throw new Error('请填写作者提供的 HTTPS 直链');
            if(!arg.url&&!arg.path)break;
            close();
            try{
                const files=await busy('导入并验证 PMX',()=>call('importSource',arg));
                matchDialog({candidates:files,total:files.length});
            }catch(e){matchDialog(null,e.message)}
            break;
        }
        default:return false;
    }
    return true;
}
