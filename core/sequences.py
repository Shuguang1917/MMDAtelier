"""Linked timeline edits and expression composition. All exports remain copies."""
from pathlib import Path
import wave
import numpy as np
import vmdio
from audio import wav_meta
from common import Output, check_path, bounded, safe_basename, table

def trim_wav(src,dest,lo,hi):
    meta=wav_meta(src);rate=meta['rate']
    first=(int(lo)*rate+15)//30
    stop=((int(hi)+1)*rate+15)//30
    if first>=meta['samples'] or stop>meta['samples']+rate//30:raise ValueError('WAV 长度不足以覆盖选中区间，请缩短区间或取消同步裁音频')
    stop=min(stop,meta['samples'])
    with wave.open(str(src),'rb') as f,wave.open(str(dest),'wb') as out:
        out.setparams(f.getparams());f.setpos(first)
        remain=stop-first
        while remain:
            n=min(remain,rate)
            buf=f.readframes(n)
            if len(buf)!=n*f.getsampwidth()*f.getnchannels():raise ValueError('WAV 内容提前结束')
            out.writeframesraw(buf);remain-=n
    if wav_meta(dest)['samples']!=stop-first:raise ValueError('WAV 长度校验未通过')

def timeline(a,export=False):
    if a.get('sheetOnly'):return vmdio.timeline(a,True)
    if not a.get('pair') and not a.get('wav'):return vmdio.timeline(a,export)
    p=check_path(a['path'],'.vmd',256)
    v=vmdio.load(p)
    lo=bounded(a.get('start',0),0,4294967295,'起始帧',True)
    hi=bounded(a.get('end') if a.get('end') not in (None,'') else v.end,lo,4294967295,'结束帧',True)
    side=check_path(a['pair'],'.vmd',256) if a.get('pair') else None
    if side and side==p:raise ValueError('联动文件与当前文件相同')
    main,stats=vmdio.reshape(v,a);stats['info']=main.info()
    if side:
        other=vmdio.load(side)
        if bool(len(v.camera))==bool(len(other.camera)):raise ValueError('联动需要一份相机 VMD 和一份角色动作 VMD')
        link,more=vmdio.reshape(other,dict(a,tracks=vmdio.KEYS,end=hi))
        stats.update(partner=link.info(),linked=more)
    if a.get('wav'):
        if a.get('speed',1)!=1 or a.get('offset',0)!=0 or not a.get('zero',True):
            raise ValueError('裁剪 WAV 需保持 1 倍速度、零偏移，并从第 0 帧开始')
        wav=check_path(a['wav'],'.wav',1536)
        info=wav_meta(wav)
        if hi>info['frames'] or lo*info['rate']>=info['samples']*30:raise ValueError('WAV 未覆盖完整区间，请缩短区间或关闭裁音频')
    if not export:return stats
    o=Output(a.get('out'),'联动裁剪_'+p.stem)
    with o as folder:
        texts=[f'帧区间 {lo}–{hi}（含），速度 {a.get("speed",1)}×，偏移 {a.get("offset",0)} 帧。']
        for path,seq,summary in [(p,main,stats)]+([(side,link,more)] if side else []):
            label='镜头' if len(seq.camera) else '动作'
            (folder/(label+'.vmd')).write_bytes(seq.checked())
            if len(seq.camera):(folder/'分镜表.csv').write_bytes(vmdio.shotfile(vmdio.shots(seq.camera,a.get('threshold',1))))
            texts.append(f'{label}  {path}\n输出末帧 {seq.end}，裁去 {summary["dropped"]} 条区间外记录，合并 {summary["conflicts"]} 条冲突。')
        if a.get('wav'):
            trim_wav(wav,folder/'区间.wav',lo,hi)
            texts.append('按 30 fps 截取的音频 '+str(wav))
        texts.append('按相同时间范围处理原关键帧。未在边界补帧，因此两份文件的首个、末个有效关键帧未必同帧。请检查剪切点姿势与 IK。')
        (folder/'处理说明.txt').write_text('\n'.join(texts),encoding='utf-8-sig')
    return o.result(**stats)

def overlay(a,export=False):
    """Add expression VMD to a base character motion without merging unrelated channels."""
    p=check_path(a.get('motion'),'.vmd',256)
    q=check_path(a.get('extra'),'.vmd',256)
    if p==q:raise ValueError('请选择另一份包含表情轨道的 VMD')
    dst=vmdio.load(p).copy();src=vmdio.load(q)
    if not len(dst.bones) and not len(dst.arr[1]):raise ValueError('底层文件需要角色动作或表情')
    if dst.sections<2:dst.sections=2
    if not len(src.arr[1]):raise ValueError('所选补充 VMD 没有表情')
    add=src.arr[1].copy();left=dst.arr[1]
    delta=bounded(a.get('offset',0),-9999999,9999999,'表情时间偏移',True)
    gain=bounded(a.get('gain',1),0,5,'表情倍率')
    policy=a.get('policy','replace')
    if policy not in ('replace','base','extra','abort'):raise ValueError('未知的冲突策略')
    t=add['f1'].astype('int64')+delta
    if t.min()<0 or t.max()>4294967295:raise ValueError('偏移后表情帧号超出 VMD 范围')
    add['f1']=t
    if gain!=1:add['f2']=np.clip(add['f2'].astype(float)*gain,0,1)
    names=set(add['f0']);shared=set(left['f0'])&names
    if policy=='abort' and shared:raise ValueError('存在同名表情 · '+'、'.join(vmdio.text(k) for k in sorted(shared))[:300])
    if policy=='replace':left=left[~np.isin(left['f0'],list(names))]
    channels=(add,left) if policy=='base' else (left,add)
    total=np.concatenate(channels)
    keep={}
    for i,r in enumerate(total):keep[(r['f0'],r['f1'])]=i
    combined=total[list(keep.values())]
    combined=combined[np.argsort(combined['f1'],kind='stable')]
    result=dict(count=len(combined),inserted=len(add),removed=len(dst.arr[1])+len(add)-len(combined),
        shared=sorted(map(vmdio.text,shared)),names=sorted(map(vmdio.text,names)),first=int(t.min()),last=int(t.max()))
    if not export:return result
    dst.arr[1]=combined
    o=Output(a.get('out'),'合入表情_'+p.stem)
    with o as folder:
        (folder/'动作与表情.vmd').write_bytes(dst.checked())
        (folder/'合并明细.csv').write_bytes(table(['表情名','原动作记录','补充记录','合并后记录'],[
            [vmdio.text(s),int((vmdio.load(p).arr[1]['f0']==s).sum()),int((add['f0']==s).sum()),int((combined['f0']==s).sum())] for s in sorted(names)]))
    return o.result(**result)
