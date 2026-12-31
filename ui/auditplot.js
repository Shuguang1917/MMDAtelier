import {$,ic,clamp,fmt,btn} from './common.js';

// The worker sends 30 fps samples. Keep all frame positions for exact picking,
// bucketing only for drawing so a one-frame outlier remains visible.
export function plotPanel(r){
    const data=r.trace;
    if(!data||!r.summary.visible)return '';
    return `<section class="deviation" aria-label="逐帧构图偏差">
        <div class="between wrap">
            <div class="row gap4"><strong>逐帧偏差</strong><span class="trace-key trace-old">原镜头</span><span class="trace-key trace-new">适配后</span></div>
            <button class="trace-scale" type="button" aria-pressed="false" title="只看适配后曲线，便于观察较小的偏差">${ic('zoom_in',17)}聚焦适配后</button>
        </div>
        <div class="trace-area"><canvas id="trace-canvas" tabindex="0" role="slider" aria-label="按左右键定位，按回车查看所选帧" aria-valuemin="${data.first}" aria-valuemax="${data.first+data.before.length-1}"></canvas><div id="trace-cross"></div></div>
        <div class="between trace-footer"><span id="trace-values"></span>${btn('seek','跳转到此帧','play_arrow','text sm','跳转所选帧',data.first)}</div>
    </section>`;
}
export function attachPlot(r,frame){
    const board=$('#trace-canvas');if(!board)return;
    const root=$('.deviation'),bar=$('#trace-cross'),values=$('#trace-values'),scale=$('.trace-scale',root),jump=$('[data-act=seek]',root);
    const {first,before,after,flags}=r.trace;
    const n=before.length,span=Math.max(1,n-1);
    let active=clamp(Math.round((frame??r.summary.jump)-first),0,n-1),only=false,left=0,plotWidth=0;
    const peak=a=>a.reduce((m,y)=>Math.max(m,y??0),0);
    const high1=peak(before),high2=peak(after);
    function point(i){
        active=clamp(Math.round(i),0,n-1);
        const t=active+first,f=flags[active];
        const msg=q=>q==null?'—':fmt(q)+'%';
        let text='第 '+fmt(t)+' 帧　';
        if(f&1)text+=msg(before[active])+' → '+msg(after[active])+(f&4?' · 适配后出画':f&2?' · 原镜头出画':'');
        else text+='参考点在画外或无法投影';
        values.textContent=text;
        jump.dataset.v=String(t);
        bar.style.left=(left+active/span*plotWidth)+'px';
        board.setAttribute('aria-valuenow',t);
        board.setAttribute('aria-valuetext',text);
    }
    function draw(){
        const w=board.clientWidth,h=board.clientHeight;
        if(!w||!h)return;
        const dpr=Math.min(2.5,devicePixelRatio);
        board.width=Math.round(w*dpr);board.height=Math.round(h*dpr);
        const c=board.getContext('2d');c.scale(dpr,dpr);
        const style=getComputedStyle(root);
        const color=k=>style.getPropertyValue('--'+k).trim();
        const max=only?high2:Math.max(high1,high2);
        const increment=max>.1?(max>30?10:max>10?5:max>2?1:max>.5 ? .5 : .1):.02;
        const top=Number(Math.min(500,Math.max(increment,Math.ceil(max/increment)*increment)).toFixed(3));
        c.font='11px "Segoe UI","Microsoft YaHei UI",sans-serif';
        c.textAlign='right';c.textBaseline='middle';
        left=Math.max(36,Math.ceil(c.measureText(fmt(top)+'%').width)+9);
        plotWidth=Math.max(20,w-left-6);
        const floor=h-18,ys=y=>floor-Math.min(y/top,1)*(floor-9);
        const xOf=i=>left+plotWidth*i/span;
        const grid=(y,text,warn=false)=>{
            const py=ys(y);
            c.lineWidth=1;c.strokeStyle=color(warn?'warn':'border');
            c.setLineDash(warn?[4,4]:[]);c.beginPath();c.moveTo(left,py);c.lineTo(w-4,py);c.stroke();c.setLineDash([]);
            c.fillStyle=color(warn?'warn':'muted');c.fillText(text,left-7,py);
        };
        grid(0,'0');grid(top,fmt(top)+'%');
        if(top>=11&&top<=44)grid(8,'8%',true);else grid(top*.5,fmt(top*.5)+'%');
        c.fillStyle=color('muted');
        const count=w>625?6:w>395?4:2;
        for(let k=0;k<=Math.min(span,count);k++){
            const i=Math.round(k*span/Math.min(span,count));
            if(i>=n)break;
            c.textAlign=i===0?'left':i===span?'right':'center';
            c.fillText(String(first+i),xOf(i),h-6);
        }
        const stride=Math.max(1,Math.ceil(n/(plotWidth*dpr)));
        const line=(a,key)=>{
            c.strokeStyle=color(key);c.lineJoin='round';c.lineCap='round';c.beginPath();
            c.lineWidth=key==='primary'?2.1:1.6;
            let pen=false;
            for(let i=0;i<n;i+=stride){
                const end=Math.min(i+stride,n);let b=-1;
                for(let k=i;k<end;k++)if(a[k]!=null&&(b<0||a[k]>a[b]))b=k;
                if(b<0){pen=false;continue}
                const x=xOf(b),y=ys(a[b]);
                if(!pen){c.moveTo(x,y);c.lineTo(x+.15,y)}else c.lineTo(x,y);
                pen=true;
            }
            c.stroke();
        };
        if(!only)line(before,'clay');
        line(after,'primary');
        c.fillStyle=color('red');
        for(let i=0;i<n;i++)if(flags[i]&4)c.fillRect(xOf(i)-.65,0,1.3,4);
        point(active);
    }
    const pick=e=>clamp((e.clientX-board.getBoundingClientRect().left-left)/plotWidth,0,1)*span;
    board.onpointermove=e=>point(pick(e));
    board.onclick=e=>{point(pick(e));jump.click()};
    board.onkeydown=e=>{
        const keys={ArrowLeft:-1,ArrowRight:1,ArrowDown:-1,ArrowUp:1};
        if(Object.hasOwn(keys,e.key))point(active+keys[e.key]*(e.shiftKey?10:1));
        else if(e.key==='Home')point(0);
        else if(e.key==='End')point(n-1);
        else if(e.key==='Enter'||e.key===' '){e.preventDefault();jump.click();return}
        else return;
        e.preventDefault();
    };
    scale.onclick=()=>{
        only=!only;root.classList.toggle('after-only',only);scale.setAttribute('aria-pressed',String(only));
        scale.innerHTML=ic(only?'zoom_out':'zoom_in',17)+(only?'两条曲线':'聚焦适配后');
        draw();
    };
    // The observer is tied to this dialog's DOM, including when its body is replaced.
    const observer=new ResizeObserver(draw);observer.observe(board);
    document.addEventListener('palettechange',draw);
    const retired=new MutationObserver(()=>{
        if(!board.isConnected||!$('#modal').open){observer.disconnect();retired.disconnect();document.removeEventListener('palettechange',draw)}
    });
    retired.observe($('#modal'),{childList:true,attributes:true,attributeFilter:['open']});
    draw();
}
