import {$,$$,esc,ic,btn,ib,pill,heading,section,empty,note,seg,asset,roleNames,S,call,runExport,base,fmt,clamp} from './common.js';

let analysis=null,level='all',serial=0;
const mapping={err:['异常','bad','error'],warn:['复查','warn','warning'],ok:['通过','good','check_circle']};
const goText={fit:'镜头适配',timeline:'时间轴',textures:'贴图整理',mapping:'轨道映射',beat:'节拍标记',materials:'材质分组'};
function paint(){
    const counts=k=>analysis.items.filter(r=>r.level===k).length;
    const errors=counts('err'),warn=counts('warn'),ok=counts('ok');
    const headline=errors?'有 '+errors+' 项需要处理':warn?'有 '+warn+' 项建议复查':'本次检查通过';
    const items=analysis.items.filter(t=>level==='all'||t.level===level);
    $('#diagnosis').innerHTML=`<div class="health-summary">
       <div class="health-ring" style="--ok:${100*ok/analysis.items.length}%;--caution:${100*(ok+warn)/analysis.items.length}%">${ic(errors?'error':warn?'troubleshoot':'task_alt',34)}</div>
       <div class="grow"><h2>${headline}</h2><div class="row wrap">${pill(errors+' 异常','bad')+pill(warn+' 复查','warn')+pill(ok+' 通过','good')}</div></div>
       ${btn('runCheck','重新检查','refresh','outline sm')}</div>
       <div class="filters">${seg('level',level,[['all','全部'],['err','异常'],['warn','复查'],['ok','通过']],'small')}</div>
       <div class="data-scroll diagnosis-list">${items.length?items.map(t=>`<div class="report-item"><div class="report-symbol ${mapping[t.level][1]}">${ic(mapping[t.level][2],21,true)}</div><div class="grow"><h4>${esc(t.title)}</h4><p>${esc(t.detail)}</p></div>${btn('go',goText[t.go]||'查看','arrow_outward','text sm','',t.go)}</div>`).join(''):empty('done_all','这一类没有记录','可以切换其他筛选条件。')}</div>`;
}
export async function mount(page,n){
    serial=n;level='all';
    const any=roleNames.some(k=>S.p.paths[k]);
    const result=any?await call('check',S.payload()):null;
    if(n!==S.serial)return;
    analysis=result;
    $('#main').innerHTML=heading('工程体检','核对模型与动作匹配、贴图和时长',S.models()+btn('assets','管理素材','folder_open','outline'))+
        `<div class="split"><div class="card data-panel" id="diagnosis">${any?'':empty('fact_check','先加入要检查的素材','可以只检查一份文件，也可以把模型、动作、镜头和音乐放在一起。',btn('import','导入素材','add','primary'))}</div>
        <aside class="card panel"><div class="panel-head"><h2>本次检查</h2>${pill(roleNames.filter(k=>S.p.paths[k]).length+' / 5 份','purple')}</div>
        <div class="panel-body stack tight">${roleNames.map(k=>asset(k,true)).join('')}
         ${analysis?.data?.target?`<hr><div class="stack tight"><h3>模型概况</h3><div class="stats-grid">${[['顶点','vertices'],['三角面','faces'],['骨骼','bones'],['表情','morphs'],['刚体','rigid'],['关节','joints']].map(([t,k])=>`<div><small>${t}</small><strong>${analysis.data.target[k]==null?'—':fmt(analysis.data.target[k])}</strong></div>`).join('')}</div></div>`:''}
         ${note('检查针对源文件。体检不会模拟布料、物理或 MME，也不能判断所有穿模与音画同步问题。')}</div>
         <div class="panel-foot">${ib('selectOut','folder_open','选择导出目录')+btn('writeCheck','导出检查报告','file_export','primary large','','',any?'':'disabled')}</div></aside></div>`;
    if(analysis)paint();
}
export async function act(a,v){
    if(a==='runCheck')S.refresh();
    if(a==='level'){level=v;paint()}
    if(a==='writeCheck')await runExport('exportCheck',S.payload(),'工程体检报告已生成');
}
