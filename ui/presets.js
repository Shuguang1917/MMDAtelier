import {$,esc,btn,ib,ic,note,modal,close,notice,load,store,S,field,fmt} from './common.js';
import {defaults} from './project.js';

const omit=['shots','from','to','range','fade','ref'];
const modes=['等比缩放','智能关键帧','逐帧采样'];
function values(){
    return Object.fromEntries(Object.entries(S.p.fit).filter(([k])=>!omit.includes(k)));
}
function all(){
    const list=load('camera-presets',[]);
    return Array.isArray(list)?list:[];
}
function description(a){
    return (a.kind==='motion'?'动作 · 水平 '+fmt(a.stride)+'×':modes[a.mode]+' · 距离 '+fmt(a.zoom)+'×')+(a.kind==='both'?' · 联动':'');
}
export function showPresets(){
    const r=all();
    modal('我的适配预设',`<div class="stack">
       ${note('在本机保存导出类型与适配参数。素材路径、原角色高度、全局区间和单独分镜微调仍使用当前项目的设置。','purple','bookmark')}
       <div class="row end" style="align-items:end"><div class="grow">${field('preset-title','当前参数 · '+description(S.p.fit),'','maxlength="32" placeholder="例：舞台全身或半身特写"')}</div>${btn('savePreset','保存','add','primary')}</div>
       <div class="stack tight">${r.map(({name,params},i)=>`<div class="list-entry">
          <button class="entry-btn grow" data-act="applyPreset" data-v="${i}">${ic('bookmark',20)}<div class="min0"><strong class="clip">${esc(name)}</strong><small class="clip">${esc(description(params))}</small></div></button>
          ${btn('applyPreset','应用','','tonal sm','',i)}${ib('dropPreset','delete','删除预设',i,'small')}</div>`).join('')||'<small>还没有保存的预设。保存后可用于不同模型和项目。</small>'}</div>
     </div>`,btn('close','完成','','text'),'wide','bookmarks');
}
export function savePreset(){
    const el=$('[data-key="preset-title"]'),name=el.value.trim(),list=all();
    if(!name){el.focus();throw new Error('请为预设起一个名字')}
    if(list.length>=50)throw new Error('可保存 50 项，请先删除不常用的预设');
    if(list.some(x=>x.name===name))throw new Error('已有同名预设，请换一个名字。');
    list.unshift({name,params:values()});
    if(!store('camera-presets',list))throw new Error('本地空间不足，请先整理预设');
    showPresets();
}
export function removePreset(i){
    const list=all(),previous=list.splice(i,1)[0];store('camera-presets',list);showPresets();
    const el=$('#modal-error');
    el.innerHTML=`<div class="between"><span>已删除 ${esc(previous.name)}</span>${btn('restorePreset','撤销','','text sm')}</div>`;
    $('[data-act=restorePreset]').onclick=e=>{e.stopPropagation();list.splice(i,0,previous);store('camera-presets',list);showPresets()};
}
export function usePreset(i){
    const a=all()[i];if(!a)throw new Error('预设已删除');
    close();notice('已使用预设 · '+a.name);
    return Object.fromEntries(Object.entries(a.params).filter(([k])=>!omit.includes(k)&&Object.hasOwn(defaults().fit,k)));
}
