"""Local PCM WAV analysis. Designed for 30-fps MMD timing, no cloud audio."""
import wave, math, hashlib
from functools import lru_cache
import numpy as np
from common import CACHE, Output, bounded, check_path, fingerprint, table, safe_basename
from vmdio import Vmd, MORPH, fixed

def wav_meta(p):
    p=check_path(p,'.wav',1536)
    try:
        with wave.open(str(p),'rb') as w:
            rate=w.getframerate();n=w.getnframes();channels=w.getnchannels();width=w.getsampwidth()
            if not 8000<=rate<=384000 or not 1<=channels<=16 or not 1<=width<=4 or not n:
                raise ValueError("WAV 参数不受支持")
            return dict(rate=rate,channels=channels,bits=width*8,samples=n,seconds=n/rate,frames=round(30*n/rate))
    except (wave.Error,EOFError):
        raise ValueError('请选择未压缩 PCM WAV（8 / 16 / 24 / 32 位整数），不支持浮点或扩展格式')

def pcm(buf,width,channels):
    if width==1:x=(np.frombuffer(buf,'u1').astype('f')-128)/128.
    elif width in (2,4):x=np.frombuffer(buf,'<i%d'%width).astype('f')/float(2**(width*8-1))
    else:
        v=np.frombuffer(buf,'u1').reshape(-1,3).astype('i4')
        y=(v[:,0]<<8)|(v[:,1]<<16)|(v[:,2]<<24)
        x=y.astype('f')/2147483648.
    return x.reshape(-1,channels)

def tempo(flux):
    a=np.maximum(0,flux.astype(float))
    if len(a)<350 or a.max()<1.e-5:return None,0,0
    a=np.minimum(a,max(np.percentile(a,99.5),a.max()*.08))
    a=np.convolve(a,[.2,.5,1,.5,.2],'same')
    a-=a.mean()
    n=len(a);energy=a@a
    if energy<1e-8:return None,0,0
    cor=np.fft.irfft(abs(np.fft.rfft(a,1<<(2*n-1).bit_length()))**2)[:min(n//2,410)]/energy
    lags=np.arange(30,101)
    corr=cor[lags].copy()
    # Reject spurious double-period candidates while preserving a strongly periodic click.
    for k,w in ((2,.32),(3,.18),(4,.1)):
        mask=lags*k<len(cor)
        corr[mask]+=w*cor[lags[mask]*k]
    score=corr*np.exp(-.12*np.log(6000/lags/120)**2)
    m=lags[np.argmax(score)]
    # A short beat can alternate between two quantised positions across 10 ms windows.
    # Check submultiples of the best integer period against *actual* onsets.
    for mult in (3,2):
        candidate=float(m)/mult
        if candidate<29.8:continue
        i=max(30,int(round(candidate)))
        region=np.arange(max(30,i-1),min(100,i+1)+1)
        alt=region[np.argmax(cor[region])]
        if abs(alt-candidate)<1.2 and cor[alt]>max(.22,.64*cor[m]):
            m=alt;break
    strength=round(float(max(0,min(1,cor[m]))),3)
    if strength<.085:return None,0,strength
    # Refine period from later peaks to reduce drift over long songs.
    lag=float(m)
    for k in range(2,12):
        exp=lag*k
        if exp>=len(cor)-3:break
        l=max(1,round(exp-2));r=min(len(cor)-1,round(exp+2))
        i=int(l+np.argmax(cor[l:r+1]));v=cor[i]
        if v>max(.05,cor[m]*.3):
            off=.5*(cor[i-1]-cor[i+1])/(cor[i-1]+cor[i+1]-2*v-1e-12)
            lag=(i+np.clip(off,-.5,.5))/k
    # Refit the period over many attacks when the track has a stable pulse.
    peaks=np.flatnonzero((a[1:-1]>a[:-2])&(a[1:-1]>=a[2:])&(a[1:-1]>a.max()*.18))+1
    if len(peaks)>=6:
        steps=np.diff(peaks)
        step=float(np.median(steps))
        if 29.9<=step<=100.1 and np.mean(np.abs(steps-step)<=2)>.86:
            period=(peaks[-1]-peaks[0])/(len(peaks)-1)
            if 29.9<=period<=100.1 and abs(lag/period-round(lag/period))<.05 and lag/period>.9:lag=period
        cells=np.rint((peaks-peaks[0])/lag)
        mask=np.abs(peaks-peaks[0]-cells*lag)<min(3.,lag*.085)
        if mask.mean()>.68 and np.ptp(cells[mask])>5:
            z=cells[mask]-cells[mask].mean()
            fit=float((z@peaks[mask])/(z@z))
            if abs(fit-lag)<.35:lag=fit
    bpm=round(6000/lag,2)
    if abs(round(bpm)-bpm)<.19:bpm=int(round(bpm))
    period=6000/bpm
    phase=np.bincount((np.rint(np.arange(n)%period).astype('i')%round(period)),weights=a)
    first=int(np.argmax(phase))
    if len(peaks):
        start=max(0,peaks[0]-min(6,period*.15))
        first=max(0,int(round(first+max(0,math.ceil((start-first)/period))*period)))
    return bpm,first*10,strength

@lru_cache(maxsize=2)
def _analyse(p,stamp):
    m=wav_meta(p)
    if m['seconds']>3600:raise ValueError('一次最多分析 60 分钟的 WAV，请先分段')
    ch=m['channels'];rate=m['rate'];width=m['bits']//8
    key=hashlib.sha256(('pcm2'+str(p)+stamp).encode()).hexdigest()[:32]+'.wav'
    dest=CACHE/key
    waves=[];energy=[];attacks=[];peak=0;prev=None;frames=0
    with wave.open(str(p),'rb') as w,wave.open(str(dest),'wb') as o:
        o.setnchannels(1);o.setsampwidth(2);o.setframerate(24000)
        # Process whole seconds in chunks. Exact source samples retained only in memory.
        while frames<m['samples']:
            data=w.readframes(min(rate*3,m['samples']-frames))
            if not data:raise ValueError('WAV 音频长度小于文件头声明值')
            x=pcm(data,width,ch);frames+=len(x)
            n=max(1,round(24000*len(x)/rate))
            mono=x.mean(axis=1)
            peak=max(peak,float(np.max(abs(x))))
            if np.mean(mono**2)<.002*np.mean(x[:,0]**2):mono=x[:,0]
            y=np.interp(np.arange(n)*rate/24000., np.arange(len(mono)),mono).astype('f')
            o.writeframesraw((np.clip(y,-1,1)*32767).astype('<i2').tobytes())
            y=np.pad(y,(0,(-len(y))%240));bins=y.reshape(-1,240)
            waves.extend(np.max(abs(bins),axis=1));energy.extend(np.sqrt(np.mean(bins**2,axis=1)))
            spectrum=np.log1p(np.abs(np.fft.rfft(bins*np.hanning(240),axis=1))[:,:90]*5)
            prev0=prev if prev is not None else spectrum[0]*0
            attacks.extend(np.maximum(0,np.diff(spectrum,axis=0,prepend=prev0[None])).mean(1))
            prev=spectrum[-1]
    # Combine a full-window energy rise with Hann-windowed spectral changes.
    # This avoids losing transients falling exactly on a window boundary.
    onset=np.maximum(0,np.diff(np.log1p(np.array(energy)*80),prepend=0))
    spectral=np.array(attacks)
    bpm,offset,confidence=tempo(onset/max(onset.max(),.0001)*.62+spectral/max(spectral.max(),.0001)*.38)
    wv=np.array([max(g) for g in np.array_split(np.array(waves),min(len(waves),1600))])
    m.update(audio=key,peak=round(peak,4),bpm=bpm,offset=offset,confidence=confidence,wave=np.rint(wv*255).astype('i').tolist())
    return m,np.array(energy)

def analyse(args):
    p=check_path(args['path'],'.wav',1536)
    return _analyse(p,fingerprint(p))[0]

def grid(args,export=False):
    bpm=bounded(args.get('bpm',120),20,400,'BPM')
    start=bounded(args.get('offset',0),-3600000,3600000,'首拍毫秒')
    beats=bounded(args.get('beats',4),1,32,'每小节拍数',True)
    div=bounded(args.get('div',1),1,8,'每拍分割',True)
    sec=wav_meta(args['path'])['seconds'] if args.get('path') else bounded(args.get('seconds',60),.1,3600,'时长')
    dt=60/bpm/div
    begin=max(0,math.ceil(-start*.001/dt-1e-8))
    stop=math.ceil((sec-start*.001)/dt-1e-9)
    if stop<=begin:raise ValueError('首拍已超出音频长度')
    if stop-begin>250000:raise ValueError('节拍标记过密，请降低分割数')
    rows=[]
    for i in range(begin,stop):
        t=start*.001+i*dt
        f=math.floor(t*30+.50000000001)
        rows.append([1+i//(beats*div),i//div%beats+1,i%div+1,round(t,5),f,round((f/30-t)*1000,3)])
    result=dict(rows=rows[:500],count=len(rows),repeats=len(rows)-len(set(r[4] for r in rows)),seconds=sec)
    if not export:return result
    folder=Output(args.get('out'),'节拍标记')
    with folder as d:
        (d/'节拍表.csv').write_bytes(table(['小节','拍','细分','秒','MMD帧_30fps','取整偏差_ms'],rows))
        (d/'重拍帧.txt').write_text(' '.join(str(r[4]) for r in rows if r[1:3]==[1,1]),'utf-8-sig')
    return folder.result(count=len(rows),repeats=result['repeats'])

def lips(args):
    p=check_path(args['path'],'.wav',1536)
    m,y=_analyse(p,fingerprint(p))
    gain=bounded(args.get('gain',.9),0,3,'强度')
    gate=bounded(args.get('gate',.1),0,.95,'噪声门')
    step=bounded(args.get('step',2),1,12,'采样间隔',True)
    off=bounded(args.get('shift',0),-900,900,'帧偏移',True)
    k=bounded(args.get('smooth',2),0,20,'平滑',True)
    name=fixed(args.get('morph','あ'))
    if y.max()<.0001:raise ValueError('音频接近静音，无法生成有效口型')
    y=y/max(np.percentile(y,97),.0001)
    if k:y=np.convolve(np.pad(y,(k,k)),np.ones(2*k+1)/(2*k+1),'valid')
    y=np.clip((y-gate)*gain/(1-gate),0,1)
    t=np.arange(max(0,-off),max(1,m['frames']),step)
    if not len(t):raise ValueError('偏移超出音频时长')
    weights=np.interp(t*100/30.,np.arange(len(y)),y)
    result=Vmd(name='MMD Atelier')
    a=np.zeros(len(t)+1,dtype=MORPH);a['f0']=name
    a['f1'][:-1]=t+off;a['f2'][:-1]=weights
    a['f1'][-1]=t[-1]+off+step
    result.arr[1]=a
    o=Output(args.get('out'),'音量口型_'+p.stem)
    with o as d:(d/'音量口型.vmd').write_bytes(result.checked())
    return o.result(count=len(a))

