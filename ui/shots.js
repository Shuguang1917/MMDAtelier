import {plotPanel,attachPlot} from './auditplot.js';
import {$,$$,esc,ic,ib,btn,pill,note,field,num,heading,modal,close,notice,fail,S,call,fmt,busy} from './common.js';

function source(stats,index){
    const list=stats?.sourceShots;
    if(!list?.length)throw new Error('需要先加入目标模型与镜头，并选用镜头导出模式');
    return index==null?list:list[Math.max(0,index)];
}
const adjustment=s=>S.p.fit.shots.find(a=>a.from===s.start&&a.to===s.end);
export function shotList(stats,f){
    const list=source(stats);
    modal('分镜导航与微调',`<div class="stack tight">${note('按源镜头的相邻帧突变估计切点。点帧号跳转，点右侧按钮单独修改这一段。')}
      ${list.slice(0,1600).map((r,i)=>`<div class="shotline ${r.start<=f&&f<=r.end?'is-current':''}">
        <button class="grow" data-act="seek" data-v="${r.start}">${pill('#'+(i+1),'purple')}<strong>${fmt(r.start)} – ${fmt(r.end)} 帧</strong>
        <small>${fmt(r.sec)} 秒 · ${r.fov}° · ${fmt(r.keys)} 帧点</small></button>
        ${btn('shotEdit',adjustment(r)?'已微调':'微调','tune',adjustment(r)?'tonal sm':'ghost sm','',i)}</div>`).join('')}
        </div>`,(S.p.fit.shots.length?btn('clearShots','清空微调','','text'):'')+btn('close','完成','','primary'),'wide','movie_filter');
    $('.shotline.is-current')?.scrollIntoView({block:'center'});
}
export function shotEdit(stats,i){
    const shot=source(stats,i),a=adjustment(shot),p=a||{x:0,y:0,zoom:1,fov:0,roll:0};
    modal('微调第 '+shot.index+' 段',`<div class="stack">
      <div class="between">${pill(shot.start+' – '+shot.end+' 帧','purple','movie_filter')}<span class="subtle">${fmt(shot.sec)} 秒 · ${shot.keys} 个源关键帧</span></div>
      <div class="grid2">${num('shotX','主体向右移 · %',p.x,-60,60,.1)+num('shotY','主体向上移 · %',p.y,-60,60,.1)}</div>
      <div class="grid3">${num('shotZoom','距离倍率',p.zoom,.25,4,.01)+num('shotFov','视角增量 °',p.fov,-160,160)+num('shotRoll','滚转增量 °',p.roll,-180,180,.1)}</div>
      ${note('按当前 '+S.p.view.aspect+' 取景，通过镜头中心平移来移动主体。负值向左或向下。百分比按相机焦点平面估算。','purple','screen_rotation_alt')}
      ${note('独立应用于该段，叠加在全局适配之后。仅修改区间内的镜头记录，边界会受原曲线插值影响。')}
      </div>`,(a?btn('clearShot','取消本段微调','','text','',i):'')+btn('shots','分镜表','list','ghost')+btn('saveShot','应用并定位','check','primary','',i),'wide','tune');
}
export function applyShot(action,i,stats){
    if(action==='clearShots'){S.remember();S.p.fit.shots=[];S.mark();close();return null}
    const shot=source(stats,i);
    const list=S.p.fit.shots.filter(a=>a.from!==shot.start||a.to!==shot.end);
    if(action==='saveShot'){
        const get=k=>{
            const el=$('[data-key="shot'+k+'"]');
            if(!el.value||!el.validity.valid)throw new Error('请检查输入范围和数值精度');
            return +el.value;
        };
        list.push({from:shot.start,to:shot.end,x:get('X'),y:get('Y'),zoom:get('Zoom'),roll:get('Roll'),fov:get('Fov')});
    }
    S.remember();S.p.fit.shots=list;S.mark();close();
    notice(action==='saveShot'?'第 '+shot.index+' 段微调已应用':'已取消本段微调');
    return shot.start;
}
const pct=x=>x==null?'—':fmt(x)+'%';
export async function auditDialog(){
    if(!S.p.paths.target||!S.p.paths.camera||!S.p.paths.source){
        modal('构图巡检',note('需要目标模型、原角色参考 PMX 与镜头 VMD。加入动作后可按动态姿态比较，否则以站姿估算。','purple','info'),
            btn('close','关闭','','text')+btn('assets','管理项目素材','folder_open','primary'),'','troubleshoot');return;
    }
    const r=await busy('逐帧投影参考角色与目标模型',()=>call('audit',{...S.payload(),trace:true}),true);
    const s=r.summary;
    const card=(title,text,tip)=>`<div><small>${esc(title)}</small><strong>${esc(text)}</strong><small>${esc(tip)}</small></div>`;
    const list=[...r.rows].sort((a,b)=>Number(b.review)-Number(a.review)||a.index-b.index);
    modal('构图巡检',`<div class="stack">
         <div class="between wrap"><div class="row wrap">${pill(r.anchor,'purple','center_focus_strong')+pill(r.aspect)+pill(r.static?'静态站姿':'动作采样')}</div>${pill(r.need+' 段建议复查',r.need?'warn':'good')}</div>
         <div class="grid3 audit-summary">${card('原镜头 → 适配后',s.lostBefore+' → '+s.lostAfter+' 帧','锚点出画')+
          card('平均偏差',pct(s.old)+' → '+pct(s.new),'相对画面高度')+
          card('可比帧 / 总帧数',fmt(s.usable)+' / '+fmt(r.frames),'参考锚点在画内')}</div>
         ${plotPanel(r)}
         <small>按参考锚点在画内的透视帧估算。适配后出画或偏差超过画高 8% 的片段会标记复查。曲线顶端红线代表出画，点击曲线可定位。</small>
         <div class="audit-table"><table class="data-table"><thead><tr><th>分镜</th><th>帧区间</th><th>出画</th><th>平均偏差</th><th>峰值偏差</th><th>最大偏差帧</th></tr></thead>
           <tbody>${list.slice(0,800).map(a=>`<tr><td>${pill('#'+a.index,a.review?'warn':a.visible?'good':'')}</td><td>${a.start}–${a.end}</td><td>${a.lostBefore} → ${a.lostAfter}</td><td>${pct(a.old)} → ${pct(a.new)}</td><td>${pct(a.peak)}</td><td>${btn('seek','第 '+a.jump+' 帧','play_arrow','text sm','跳转复查',a.jump)}</td></tr>`).join('')}</tbody></table></div>
         <small>按骨骼估算，未计算 IK、遮挡、网格与物理。“—” 表示无可比帧。故意偏离参考构图的段落可忽略。跳转优先定位出画帧。</small>
         </div>`,btn('close','关闭','','text')+btn('adoptLock','试用逐帧补偿','auto_fix_high','tonal','切换为逐帧，强度 75%，修正上限为画高 10%')+btn('auditExport','导出巡检 CSV','table_view','primary'),'xwide','troubleshoot');
    attachPlot(r,r.summary.jump??S.p.view.frame);
}
