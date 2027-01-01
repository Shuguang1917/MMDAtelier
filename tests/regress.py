"""Regression suite: writable paths are isolated in a temporary folder."""
from pathlib import Path
import os,sys,tempfile,unittest,zipfile,wave,json,struct,hashlib,math,io,shutil
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'core'))
temp=tempfile.TemporaryDirectory(prefix='工坊测试-')
HOME=Path(temp.name)
os.environ.update(ATELIER_DATA=str(HOME/'data'),ATELIER_CACHE=str(HOME/'preview'),ATELIER_EXPORTS=str(HOME/'exports'))
import numpy as np
from PIL import Image
from common import template_example, DEMO, Output, check_path, table, safe_basename
import vmdio as v, pmxio, assets, sources, fit, composition, preview, sequences, audio, inspectors, framing, engine, service
DEMO_FILES=template_example()

def casecopy(name):
    dst=HOME/name
    shutil.copytree(DEMO,dst)
    return {k:str(dst/Path(f).name) for k,f in DEMO_FILES.items()}

def file(r,ext):
    return next(Path(r['folder'])/f for f in r['files'] if f.lower().endswith(ext))

def clicks(dest,bpm=120,offset=.15,duration=12,rate=44100,channels=2,bits=16,silence=False):
    # Deterministic transient train used strictly as an audio timing test signal.
    n=round(duration*rate);signal=np.zeros(n,np.float64)
    if not silence:
        for index in np.rint(np.arange(offset,duration,60/bpm)*rate).astype(int):
            y=np.arange(min(round(rate*.015),n-index))/rate
            signal[index:index+len(y)]=.85*np.exp(-y/.004)*np.cos(2*np.pi*410*y)
    value=np.repeat(signal[:,None],channels,1).ravel()
    if bits==8:raw=(128+127*value).astype('u1').tobytes()
    elif bits==24:raw=(value*8388607).astype('<i4').view('u1').reshape(-1,4)[:,:3].tobytes()
    else:raw=(value*(2**(bits-1)-1)).astype('<i'+str(bits//8)).tobytes()
    with wave.open(str(dest),'wb') as w:
        w.setnchannels(channels);w.setsampwidth(bits//8);w.setframerate(rate);w.writeframes(raw)
    return str(dest)

class BinaryTests(unittest.TestCase):
    def test_01_sample_pmx(self):
        for key in ('source','target'):
            m=pmxio.load(DEMO_FILES[key])
            self.assertEqual(len(m.items),24);self.assertEqual(len(m.bones),61)
            self.assertEqual(m.rewrite(),m.data)
            buf=m.checked(['【名称】'+r.name+'···' for r in m.items],['a.png','b.bmp'])
            self.assertEqual(pmxio.Model(buf).rewrite([r.name for r in m.items],m.textures),m.data)
            self.assertEqual(len(m.mesh()),m.nv*64+m.index_count*4)
    def test_02_vmd_roundtrip(self):
        for key in ('motion','camera'):
            doc=v.load(DEMO_FILES[key])
            self.assertEqual(Path(DEMO_FILES[key]).read_bytes(),doc.copy().checked())
        self.assertEqual(v.bone.itemsize,111);self.assertEqual(v.cam.itemsize,61)
    def test_03_truncated(self):
        model=pmxio.load(DEMO_FILES['target'])
        for i in [0,2,9,18,24,32,128,1024,model.face_at,model.items[0].start,len(model.data)-1]:
            with self.assertRaises((ValueError,UnicodeError)):pmxio.Model(model.data[:i])
        raw=v.load(DEMO_FILES['motion']).bytes()
        for i in [0,10,53,56,82,111,len(raw)-1]:
            with self.assertRaises(ValueError):v.Vmd(raw[:i])
    def test_04_bad_numbers(self):
        obj=v.load(DEMO_FILES['motion']).copy();obj.bones[4]['f2'][2]=np.nan
        with self.assertRaises(ValueError):v.Vmd(obj.bytes())
        with self.assertRaises(ValueError):fit.retarget(dict(DEMO_FILES,params=dict(zoom=0)))
        with self.assertRaises(ValueError):fit.retarget(dict(DEMO_FILES,params=dict(zoom='NaN')))
    def test_05_sections(self):
        for n in range(1,7):
            doc=v.load(DEMO_FILES['motion']).copy();doc.sections=n
            if n==6:doc.tail=b'abcd'
            self.assertEqual(v.Vmd(doc.bytes()).bytes(),doc.bytes())
        with self.assertRaises(ValueError):v.reshape(doc,{})
    def test_06_conflicts(self):
        obj=v.Vmd(name='unit');a=np.zeros(3,v.MORPH);a['f0']=v.fixed('あ');a['f1']=[5,6,7];a['f2']=[.1,.4,.8];obj.arr[1]=a
        for choice,val in [('last',.8),('first',.1)]:
            out,r=v.reshape(obj,dict(start=5,speed=8,conflict=choice,offset=2))
            self.assertEqual(r['conflicts'],2);self.assertAlmostEqual(float(out.arr[1][0]['f2']),val,places=5)
            self.assertEqual(out.end,2)
        with self.assertRaises(ValueError):v.reshape(obj,dict(start=5,speed=8,conflict='error'))
        with self.assertRaises(ValueError):v.reshape(obj,dict(offset=-20))
    def test_07_mirror_six_tracks(self):
        obj=v.load(DEMO_FILES['motion']).copy()
        obj.arr[2]=v.load(DEMO_FILES['camera']).camera.copy();obj.arr[3]=np.zeros(3,v.LIGHT);obj.arr[4]=np.zeros(3,v.SHADOW)
        obj.arr[3]['f0']=[0,2,7];obj.arr[3]['f2'][:]=[1,-.5,.5];obj.arr[4]['f0']=[0,2,7]
        name=v.fixed('左足ＩＫ',20);obj.iks=[(4,struct.pack('<BI',1,1)+name+b'\1')]
        orig,_=v.reshape(obj,{});mir,_=v.reshape(obj,dict(mirror=True));back,_=v.reshape(mir,dict(mirror=True))
        self.assertEqual(orig.checked(),back.checked());self.assertEqual(v.text(mir.iks[0][1][5:25]),'右足ＩＫ')
        self.assertEqual(mir.arr[3]['f2'][0,0],-1);self.assertEqual(len(mir.info()['tracks']),6)
    def test_08_time_subset(self):
        obj=v.load(DEMO_FILES['motion']);o,stats=v.reshape(obj,dict(tracks=['morph'],start=35,end=40,speed=.5,gain=2,offset=5))
        self.assertEqual(len(o.bones),0);self.assertEqual(list(o.arr[1]['f1']),[5,11,15]);self.assertEqual(float(o.arr[1]['f2'].max()),1.)
    def test_09_linked(self):
        a=dict(path=DEMO_FILES['motion'],pair=DEMO_FILES['camera'],start=60,end=120,speed=1.5)
        r=sequences.timeline(a,True);out=Path(r['folder'])
        self.assertEqual(v.load(out/'镜头.vmd').end,40);self.assertEqual(v.load(out/'动作.vmd').end,40)
        with self.assertRaises(ValueError):sequences.timeline(dict(a,pair=a['path']))
    def test_10_safe_csv(self):
        data=table(['名称'],[['=1+1'],['+run'],['@abc'],[-1]]).decode('utf-8-sig')
        self.assertIn("'=1+1",data);self.assertIn("'+run",data);self.assertIn("'@abc",data);self.assertNotIn("'-1",data)
        self.assertEqual(safe_basename('aux'),'导出')
    def test_11_fail_atomic(self):
        o=Output(HOME,'中断')
        with self.assertRaises(ValueError):
            with o as d:
                (d/'temp.txt').write_text('abc');raise ValueError('abort')
        self.assertFalse(o.path.exists());self.assertFalse(o.tmp.exists())
    def test_12_invalid_ref(self):
        self.assertIsNone(assets.rel_path(Path(DEMO_FILES['target']),'..\\x.png'))
        self.assertIsNone(assets.rel_path(Path(DEMO_FILES['target']),'C:\\test.jpg'))
        self.assertIsNone(assets.rel_path(Path(DEMO_FILES['target']),'file.exe'))
        self.assertIsNone(assets.rel_path(Path(DEMO_FILES['target']),'//computer/file.png'))

class CameraTests(unittest.TestCase):
    def test_13_camera_style(self):
        orig=v.load(DEMO_FILES['camera']).camera
        for mode in range(3):
            stats,new,m,_=fit.retarget(dict(DEMO_FILES,params={'mode':mode}))
            core=new.camera[orig['f0']] if mode==2 else new.camera
            for k in ['f0','f3','f4']:np.testing.assert_array_equal(orig[k],core[k])
            self.assertEqual(m.checked(),Path(DEMO_FILES['motion']).read_bytes())
            self.assertEqual(stats['keys'],241 if mode==2 else 12)
    def test_14_same_model(self):
        a=dict(DEMO_FILES,source=DEMO_FILES['target'])
        for mode in range(3):
            stats,c,_,old=fit.retarget(dict(a,params={'mode':mode,'lock':.75,'smooth':3}))
            sel=c.camera[old['f0']] if mode==2 else c.camera
            np.testing.assert_allclose(sel['f1'],old['f1'],atol=1e-4)
            np.testing.assert_allclose(sel['f2'],old['f2'],atol=1e-4)
    def test_15_bake(self):
        a=v.load(DEMO_FILES['camera']).camera
        b=framing.bake(a,265)
        self.assertEqual(len(b),266);self.assertEqual(b[a['f0']].tobytes(),a.tobytes())
        self.assertEqual(float(b['f1'][-1]),float(a['f1'][-1]))
        with self.assertRaises(ValueError):framing.bake(a,60001)
        with self.assertRaises(ValueError):framing.bake(np.append(a,a[-1]),260)
    def test_16_identity_rotation(self):
        c=v.load(DEMO_FILES['camera']).camera.copy()
        right,up,back=composition.basis(c)
        basis=np.stack([right,up,back],axis=1)
        np.testing.assert_allclose(basis@basis.transpose(0,2,1),np.broadcast_to(np.eye(3),basis.shape),atol=1e-6)
        xy,valid,inside,_=composition.positions(c,c['f2'].astype(float),16/9)
        np.testing.assert_allclose(xy,.5,atol=1.e-6);self.assertTrue(valid.all());self.assertTrue(inside.all())
    def test_17_range(self):
        stats,new,_,old=fit.retarget(dict(DEMO_FILES,params={'range':True,'from':60,'to':119,'fade':3,'roll':15,'fov':5}))
        inactive=(old['f0']<60)|(old['f0']>119)
        self.assertEqual(new.camera[inactive].tobytes(),old[inactive].tobytes())
        self.assertNotEqual(new.camera[~inactive].tobytes(),old[~inactive].tobytes())
    def test_18_shot(self):
        a=dict(DEMO_FILES,params=dict(shots=[{'from':60,'to':119,'x':8,'y':4}]))
        old=fit.retarget(DEMO_FILES)[1].camera;new=fit.retarget(a)[1].camera
        mask=(old['f0']>=60)&(old['f0']<=119)
        self.assertEqual(old[~mask].tobytes(),new[~mask].tobytes())
        xy=composition.positions(new[mask],old['f2'][mask],16/9)[0]
        np.testing.assert_allclose(xy,np.tile([.58,.46],(mask.sum(),1)),atol=2.e-6)
        a['params']['shots']*=2
        with self.assertRaises(ValueError):fit.retarget(a)
    def test_19_projection(self):
        r=composition.audit(dict(DEMO_FILES,params=dict(lock=1,mode=2)))
        self.assertEqual(r['summary']['usable'],241);self.assertEqual(r['summary']['lostAfter'],0)
        self.assertLess(r['summary']['peak'],.003)
        self.assertEqual(len(r['rows']),4)
    def test_20_preview(self):
        result=preview.render(DEMO_FILES)
        for k in ['model','before','after','oldMotion','motion']:self.assertTrue((HOME/'preview'/result[k]).is_file())
        self.assertEqual(result['end'],240)
    def test_21_motion_safety(self):
        before=v.load(DEMO_FILES['motion'])
        for kind in ['both','motion']:
            status,c,after,old=fit.retarget(dict(DEMO_FILES,params={'kind':kind,'collision':True,'ground':.15}))
            self.assertEqual(before.arr[1].tobytes(),after.arr[1].tobytes())
            self.assertTrue(all(np.isfinite(after.bones[k]).all() for k in ['f2','f3']))
            self.assertNotEqual(before.bytes(),after.bytes())
            self.assertEqual(c is None,kind=='motion')
    def test_22_shots(self):
        a=v.load(DEMO_FILES['camera']).camera
        self.assertEqual([s['start'] for s in v.shots(a)],[0,60,120,180])
        self.assertEqual(len(v.shots(a[:1])),1)
        r=fit.export(DEMO_FILES);self.assertEqual(len(r['files']),3)
        self.assertTrue((Path(r['folder'])/'镜头.vmd').is_file())
    def test_23_source(self):
        n,hits=sources.match(Path(DEMO_FILES['motion']),[DEMO])
        self.assertEqual(hits[0][0],100);self.assertEqual(n,'Lumi_Ref')
        a=HOME/'ref.zip'
        with zipfile.ZipFile(a,'w') as z:
            z.write(DEMO_FILES['source'],'../../danger.pmx');z.writestr('run.bat',b'not executed')
        paths=sources.unpack(a)
        self.assertEqual(len(paths),1);self.assertEqual(paths[0].parent.parent,sources.CACHE)
        self.assertFalse((HOME/'danger.pmx').exists());self.assertEqual(sources.unpack(a),paths)
        with self.assertRaises(ValueError):sources.download('file:///test.pmx')


class AssetTests(unittest.TestCase):
    def test_24_names(self):
        a=casecopy('mat');p=Path(a['target']);raw=p.read_bytes()
        args=assets.materials({'path':str(p),'rules':{'顔':{'group':'面部','cn':'脸颊'}}})
        args.update(tag=True,prefix='M_');args['rows'][3]['cn']='左眼'
        args['rows'][5].update(cn='左眼',group=args['rows'][3]['group'])
        r=assets.export_material(args);copy=pmxio.load(file(r,'.pmx'))
        self.assertEqual(copy.items[5].name,'M_【眼部】左眼_02');self.assertEqual(copy.items[1].name,'M_【面部】脸颊')
        self.assertEqual(p.read_bytes(),raw)
        self.assertNotEqual(r['files'],assets.export_material(args)['files'])
        self.assertEqual(assets.import_rules(file(r,'.csv'))['顔']['cn'],'脸颊')
        p.write_bytes(raw+b' ')
        with self.assertRaises(ValueError):assets.export_material(args)
    def test_25_bundle(self):
        a=casecopy('bundle');p=Path(a['target'])
        r=assets.texture_scan(dict(path=str(p)));r['edge']=64
        out=assets.bundle(r);self.assertEqual(out['converted'],2)
        model=file(out,'.pmx');check=assets.texture_scan(dict(path=model))
        self.assertTrue(all(z['width']==64 and z['status']=='ok' for z in check['rows']))
        self.assertEqual(assets.texture_scan(dict(path=p))['rows'][0]['width'],1024)
        original=pmxio.load(p)
        self.assertEqual(pmxio.load(model).rewrite(textures=original.textures),original.data)
    def test_26_repair(self):
        a=casecopy('repair');p=Path(a['target']);tex=p.parent/'Lumi_shell.png'
        d=HOME/'find';d.mkdir();shutil.move(str(tex),str(d/tex.name))
        report=assets.texture_scan(dict(path=p))
        self.assertEqual(report['rows'][0]['status'],'missing')
        with self.assertRaises(ValueError):assets.bundle(report)
        report['search']=str(d)
        self.assertIn('repair',assets.texture_scan(report)['rows'][0])
        assets.bundle(report)
        (d/'sub').mkdir();shutil.copyfile(d/tex.name,d/'sub'/tex.name)
        self.assertEqual(assets.texture_scan(report)['rows'][0]['multiple'],2)
        with self.assertRaises(ValueError):assets.bundle(report)
    def test_27_dedup(self):
        a=casecopy('dup');p=Path(a['target'])
        shutil.copyfile(p.parent/'Lumi_shell.png',p.parent/'Lumi_coat.png')
        r=assets.texture_scan(dict(path=p));self.assertEqual(r['rows'][1]['duplicate'],0)
        result=assets.bundle(r);self.assertEqual(result['count'],1)
        self.assertEqual(len(set(pmxio.load(file(result,'.pmx')).textures)),1)
    def test_28_structure(self):
        r=inspectors.check(DEMO_FILES);self.assertTrue(all(t['level']=='ok' for t in r['items']))
        problems=inspectors.check(dict(DEMO_FILES,target='Z:\\no-such-dir\\no.pmx'))
        self.assertEqual(problems['items'][0]['level'],'err')
    def test_29_map(self):
        d=inspectors.mapping(DEMO_FILES);m=d['morph']['rows'][0];self.assertTrue(m['exact'])
        changes={'morph':{m['code']:{'name':'あ','gain':.75}}}
        out=inspectors.remap(dict(DEMO_FILES,only=True,changes=changes))
        v2=v.load(file(out,'.vmd'));self.assertEqual(len(v2.bones),0)
        self.assertEqual(v.text(v2.arr[1]['f0'][0]),'あ');self.assertEqual(float(v2.arr[1]['f2'].max()),.75)
        b=d['bone']['rows']
        with self.assertRaises(ValueError):inspectors.remap(dict(DEMO_FILES,changes={'bone':{b[0]['code']:{'name':b[1]['name']}}}))
    def test_30_slot(self):
        a=dict(name='まばたき',start=0,end=240,seed=1)
        p=file(inspectors.blink(a),'.vmd')
        self.assertEqual(p.read_bytes(),file(inspectors.blink(a),'.vmd').read_bytes())
        args=dict(motion=DEMO_FILES['motion'],extra=str(p),policy='replace')
        r=sequences.overlay(args,True)
        merged=v.load(file(r,'.vmd'));self.assertEqual(merged.arr[1].tobytes(),v.load(p).arr[1].tobytes())
        self.assertEqual(merged.bones.tobytes(),v.load(DEMO_FILES['motion']).bones.tobytes())
        with self.assertRaises(ValueError):sequences.overlay(dict(args,policy='abort'))
    def test_31_advanced_ranges(self):
        self.assertRaises(ValueError,inspectors.blink,dict(name='x'*16))
        self.assertRaises(ValueError,inspectors.blink,dict(end=10,lo=65))
        self.assertRaises(ValueError,assets.validate_name,'\n')

class AudioTests(unittest.TestCase):
    def test_32_read(self):
        for bits in (8,16,24,32):
            p=clicks(HOME/('audio%d.wav'%bits),bits=bits)
            info=audio.analyse(dict(path=p))
            self.assertLess(abs(info['bpm']-120),.5)
            self.assertLess(abs(info['offset']-150),30)
            self.assertEqual(info['frames'],360)
            self.assertGreater(info['peak'],.8)
            self.assertLessEqual(info['peak'],.9)
            self.assertTrue((HOME/'preview'/info['audio']).is_file())
            self.assertEqual(audio.wav_meta(HOME/'preview'/info['audio'])['samples'],24000*12)
    def test_33_manual(self):
        g=audio.grid(dict(seconds=60,bpm=120,offset=0))
        self.assertEqual(g['count'],120);self.assertEqual(g['rows'][1][4],15)
        a=audio.grid(dict(seconds=60,bpm=135,offset=-1000,div=2))
        self.assertGreaterEqual(a['rows'][0][3],0);self.assertLessEqual(max(abs(r[-1]) for r in a['rows']),16.668)
    def test_34_lips(self):
        p=clicks(HOME/'v.wav',bits=24,rate=48000,channels=1)
        result=audio.lips(dict(path=p,morph='あ',step=1))
        m=v.load(file(result,'.vmd'))
        self.assertTrue(np.any(m.arr[1]['f2']>0));self.assertEqual(m.arr[1]['f2'][-1],0)
        q=clicks(HOME/'silent.wav',bits=16,duration=5,silence=True)
        self.assertIsNone(audio.analyse(dict(path=q))['bpm'])
        with self.assertRaises(ValueError):audio.lips(dict(path=q))
    def test_35_time_audio(self):
        p=clicks(HOME/'music.wav')
        a=dict(path=DEMO_FILES['motion'],pair=DEMO_FILES['camera'],start=60,end=119,wav=p)
        result=sequences.timeline(a,True)
        self.assertEqual(audio.wav_meta(file(result,'.wav'))['samples'],88200)
        with self.assertRaises(ValueError):sequences.timeline(dict(a,speed=1.2))
        with self.assertRaises(ValueError):sequences.timeline(dict(a,end=999))
    def test_36_beats(self):
        for bpm in (60,75,80,85,90,96,100,105,117,120,125,129,140,144,150,160,165,171,180,193,200):
            p=clicks(HOME/('tap%d.wav'%bpm),bpm=bpm,duration=18)
            info=audio.analyse(dict(path=p))
            self.assertIsNotNone(info['bpm'])
            self.assertLess(abs(info['bpm']-bpm),1.5,(info['bpm'],bpm))

class ExtraTests(unittest.TestCase):
    def test_37_morph_duplicate_stream(self):
        from types import SimpleNamespace
        data=b''.join(struct.pack('<B3f',i,i+.5,1.,-2.) for i in [0,1,72,2])
        m=SimpleNamespace(ids=[0,0,1,0,0,0,1],nv=3,data=data,
            morphs=[['x',1,0,1,0,''],['x',1,0,2,13,''],['y',1,0,1,39,'']])
        q=preview.morphs(m)
        self.assertEqual(q['entries'],[['x',1],['x',1],['y',1]])
        np.testing.assert_array_equal(np.fromfile(HOME/'preview'/q['file'],dtype='<f4').reshape(-1,4)[-1],[2.,2.5,1.,2.])
    def test_38_range_negative_fov(self):
        x=dict(DEMO_FILES,params=dict(mode=2,fov=-10,range=True,fade=0,**{'from':30,'to':90}))
        _,c,_,raw=fit.retarget(x)
        base=framing.bake(raw,240)
        self.assertEqual(int(v.angles(base)[30])-10,int(v.angles(c.camera)[30]))
        self.assertEqual(v.angles(base)[29],v.angles(c.camera)[29])
        self.assertEqual(v.angles(base)[91],v.angles(c.camera)[91])

    def test_39_adaptive_keys(self):
        params=dict(mode=2,simplify=True,smooth=2,tolerance=.5,lock=.75,lockMax=.1)
        x=dict(DEMO_FILES,params=params)
        stats,c,_,raw=fit.retarget(x)
        loaded=v.Vmd(c.checked())
        self.assertTrue(set(raw['f0']).issubset(loaded.camera['f0']))
        self.assertTrue(len(raw)<len(c.camera)<241)
        self.assertLessEqual(stats['reduced']['error'],.5)
        self.assertEqual(composition.audit(x)['summary']['lostAfter'],0)
        _,dense,_,_=fit.retarget(dict(x,params=dict(params,simplify=False)))
        q=framing.bake(loaded.camera,240)
        at=loaded.camera['f0']
        for k in ['f1','f2','f3']:
            np.testing.assert_array_equal(q[at][k],dense.camera[at][k])
        np.testing.assert_array_equal(v.angles(q)[at],v.angles(dense.camera)[at])
        # Read back an actual export and recheck its frame sequence.
        sample=v.load(file(fit.export(x),'.vmd'))
        np.testing.assert_array_equal(sample.camera,loaded.camera)
        with self.assertRaises(ValueError):fit.retarget(dict(x,params=dict(params,tolerance=-.05)))
    def test_40_projection_switch(self):
        a=v.load(DEMO_FILES['camera']).copy()
        v.view(a.camera)[1:4,60]=1
        a.camera['f0']+=17
        p=HOME/'ortho.vmd'
        p.write_bytes(a.checked())
        cfg=dict(mode=2,simplify=True,smooth=2,tolerance=.1,lock=.75,lockMax=.1)
        x=dict(DEMO_FILES,params=cfg,camera=str(p))
        info,c,m,src=fit.retarget(x)
        self.assertEqual(c.camera[0]['f0'],17)
        self.assertLessEqual(info['reduced']['error'],.1)
        np.testing.assert_array_equal(v.view(framing.bake(c.camera,c.end))[:,60],v.view(framing.bake(src,c.end))[:,60])
    def test_41_single_frame_retained(self):
        a=v.load(DEMO_FILES['camera']).copy()
        a.arr[2]=a.camera[0:1]
        p=HOME/'one.vmd';p.write_bytes(a.checked())
        cfg=dict(mode=2,simplify=True,lock=.7)
        x=dict(DEMO_FILES,params=cfg,camera=str(p),motion='')
        info,c,_,_=fit.retarget(x)
        self.assertEqual(len(c.camera),1)
        self.assertEqual(info['reduced']['removed'],0)
        self.assertEqual(composition.audit(x)['summary']['usable'],1)

    def test_42_trace(self):
        r=composition.audit(dict(DEMO_FILES,trace=True))
        trace=r['trace']
        self.assertEqual(len(trace['after']),r['frames'])
        self.assertEqual(len(trace['before']),r['frames'])
        self.assertEqual(len(trace['flags']),r['frames'])
        self.assertEqual(trace['first'],0)
        self.assertEqual(max(trace['after']),r['summary']['peak'])
        self.assertEqual(sum(1 for n in trace['flags'] if n&4),r['summary']['lostAfter'])
        self.assertEqual(sum(1 for n in trace['flags'] if n&2),r['summary']['lostBefore'])
        self.assertEqual(sum(1 for n in trace['flags'] if n&1),r['summary']['visible'])
        self.assertEqual(trace['after'][r['summary']['jump']],r['summary']['peak'])

class PerformanceTests(unittest.TestCase):
    def test_43_deferred_textures(self):
        a=dict(DEMO_FILES,quality='lite',deferTextures=True)
        model=json.loads((HOME/'preview'/preview.load_mesh(a)).read_text('utf8'))
        self.assertEqual(model['quality'],'lite');self.assertEqual(model['edge'],384)
        ids={r['tid']:r['tex'] for r in model['mats'] if r['tex']}
        self.assertTrue(ids)
        self.assertFalse(any((HOME/'preview'/v).is_file() for v in ids.values()))
        request=dict(path=a['target'],sha=model['sha'],ids=list(ids),edge=384)
        found=preview.texture_chunk(request)
        for k,name in ids.items():
            self.assertEqual(found[str(k)],name)
            with Image.open(HOME/'preview'/name) as im:self.assertLessEqual(max(im.size),384)
        with self.assertRaises(ValueError):preview.texture_chunk(dict(request,sha='bad'))
        with self.assertRaises(ValueError):preview.texture_chunk(dict(request,edge=-1))

    def test_44_skeleton_preview(self):
        a=dict(DEMO_FILES,quality='skeleton')
        meta=preview.render(a)
        wire=json.loads((HOME/'preview'/meta['model']).read_text('utf8'))
        self.assertTrue(wire['wire'])
        self.assertEqual(wire['nv'],0);self.assertFalse(wire['file'])
        self.assertEqual(len(wire['bones']),61);self.assertFalse(wire['mats'])
        self.assertTrue(wire['colors'])
        self.assertEqual(meta['after'],preview.render(dict(a,quality='quality'))['after'])

    def test_45_sample_color(self):
        name=HOME/'色板.png'
        im=Image.new('RGBA',(48,16),(255,0,0,0))
        im.paste((24,200,41,255),(0,0,10,10));im.save(name)
        pixels=assets.sample_color({'path':str(name)})
        self.assertEqual(pixels,[0x18C829]*100)
        name=HOME/'色值.png'
        Image.new('RGB',(900,1200),'#123456').save(name)
        before=name.read_bytes()
        self.assertLessEqual(len(assets.sample_color(dict(path=str(name)))),6400)
        self.assertEqual(before,name.read_bytes())
        with self.assertRaises(ValueError):assets.sample_color(dict(path=DEMO_FILES['camera']))
        with self.assertRaises(ValueError):assets.sample_color(dict(path=r'\\server\pic.png'))
        Image.new('RGBA',(8,8),(0,0,0,0)).save(name)
        with self.assertRaises(ValueError):assets.sample_color(dict(path=str(name)))

    def test_46_preview_cache_matches_export(self):
        def check(cfg):
            args=dict(DEMO_FILES,params=cfg)
            cached=fit.retarget(args,reuse=True)
            fresh=fit.retarget(args)
            self.assertEqual(cached[0],fresh[0])
            self.assertEqual(cached[1].checked(),fresh[1].checked())
            self.assertEqual(cached[2].checked(),fresh[2].checked())
        for mode,kind in [(0,'camera'),(1,'both'),(2,'camera')]:
            base=dict(mode=mode,kind=kind,smooth=3,lock=.75,lockMax=.11)
            for delta in [{},dict(zoom=.73,dy=.34,dx=-1,dz=.25,roll=3,fov=4),
                          dict(zoom=1.05,range=True,**{'from':15,'to':90,'fade':8}),
                          dict(shots=[{'from':0,'to':82,'x':-.02,'y':.3,'zoom':1.2,'roll':2,'fov':-3}]),
                          dict(simplify=True,tolerance=.6),{}]:
                check(dict(base,**delta))

    def test_47_model_invalidation(self):
        args=casecopy('缓存失效')
        first=fit.retarget(args,True)[0]['height']
        shutil.copy2(args['source'],args['target'])
        second=fit.retarget(args,True)[0]['height']
        self.assertNotEqual(first,second)
        self.assertEqual(second,fit.retarget(args)[0]['height'])
        preview.flush({})
        self.assertIsNone(fit._last_plan)

    def test_48_camera_cache_limit(self):
        for i in range(93):
            last=preview.camera_blob(bytes([i])*200)
        self.assertLessEqual(len(preview._camera_cache),48)
        self.assertTrue((HOME/'preview'/last).is_file())

    def test_49_weight_formats(self):
        # BDEF1/2/4, SDEF, QDEF, different signed bone and vertex index sizes.
        from array import array
        for b in (1,2,4):
            fmt={1:'b',2:'h',4:'i'}[b]
            for uv in (0,2,4):
                m=object.__new__(pmxio.Model)
                m.ids=[1,uv,b,1,1,b,1,1];m.bones=[None]*9
                m.vertex_offsets=array('I');m.nv=5;m.index_count=3
                buf=bytearray();expected=np.zeros((5,16),'<f4')
                for k,n in enumerate([1,2,4,2,4]):
                    m.vertex_offsets.append(len(buf))
                    base=[k,1,2,3,4,5,.25,.75]
                    buf+=struct.pack('<8f',*base)+bytes(16*uv)+bytes([k])
                    ids=[1,-1,4,6][:n]
                    buf+=struct.pack('<'+fmt*n,*ids)
                    if n==1:w=[1.]
                    elif n==2:
                        buf+=struct.pack('<f',.375);w=[.375,.625]
                        if k==3:buf+=bytes(36)
                    else:
                        w=[.25]*4;buf+=struct.pack('<4f',*w)
                    buf+=bytes(4)
                    expected[k,:8]=base
                    expected[k,8:8+n]=np.clip(ids,0,8)
                    expected[k,12:12+n]=w
                m.face_at=len(buf);buf+=struct.pack('<'+{1:'B',2:'H',4:'I'}[b]*3,1,2,3)
                m.data=bytes(buf);expected[:,[2,5]]*=-1
                self.assertEqual(m.mesh(),expected.tobytes()+struct.pack('<3I',1,3,2))

    def test_50_missing_texture_deferred(self):
        a=casecopy('缺失贴图与缩略图')
        pmx=Path(a['target'])
        m=pmxio.load(pmx)
        (pmx.parent/m.textures[0]).rename(pmx.parent/'missing.png')
        data=preview.render(dict(a,deferTextures=True,quality='auto'))
        info=json.loads((HOME/'preview'/data['model']).read_text('utf8'))
        self.assertEqual(info['lost'],1)
        self.assertEqual(assets.thumbs(dict(path=str(pmx),ids=[0]))['0'],'')


    def test_51_hand_guard(self):
        arm=np.zeros((3,3))
        points=np.array([[[-1.,-.4,-.62],[-1.,-.3,-.32]]]*3)
        points[1,:,2]*=-1
        points[2,:,2]-=1
        zeros=lambda u,*args:(np.zeros(len(u)),None)
        d,b,a=engine.guard_hand(arm,points,np.array([[-.1,-1.,0]]*3),
            np.array([[[1.,-.2,0.]]]*3),np.array([[0.,0.,0.,1.]]*3),
            1.,([-1.,0.],[.5,.5]),0.,22,zeros)
        self.assertLess(a[0],b[0])
        self.assertTrue(np.all(b[1:]==0))
        self.assertLessEqual(max(np.linalg.norm(d,axis=1)),math.radians(22)+1e-8)
        self.assertLessEqual(max(np.linalg.norm(arm,axis=1)),math.radians(22)+1e-8)



    def test_52_fixed_twist(self):
        from types import SimpleNamespace
        names=['右ひじ','右手捩','右手首']
        model=SimpleNamespace(bones=[[k,i-1,-i,0.,0.,0] for i,k in enumerate(names)],
                              grants=[],fixed_axes={1:[-1.,0.,0.]})
        a=np.zeros(3,engine.bone)
        a['f0']=[engine.encode(k) for k in names]
        a['f3']=engine.turn(np.array([[0.,.3,0.],[.9,0.,0.],[0.,0.,.4]]))
        self.assertIs(engine.bake_twist(a,model,[]),a)
        model.fixed_axes[1]=[0.,1.,0.]
        b=engine.bake_twist(a,model,[])
        np.testing.assert_allclose(b['f3'][1],[0.,0.,0.,1.])
        def palm(x):
            e,j,w=x['f3']
            return engine.mul(engine.mul(e,j),w)
        np.testing.assert_allclose(palm(a),palm(b),atol=1e-6)
        self.assertIs(engine.bake_twist(b,model,[]),b)


class PreviewPhysicsTests(unittest.TestCase):
    def test_53_sparse_twist_both_sides(self):
        from types import SimpleNamespace
        for side in '左右':
            names=[side+k for k in ('腕','腕捩','ひじ','手捩','手首')]
            sign=1 if side=='左' else -1
            rig=SimpleNamespace(bones=[[k,i-1,sign*i,0.,0.,0] for i,k in enumerate(names)],
                                grants=[],fixed_axes={1:[0.,1.,0.],3:[0.,0.,1.]})
            a=np.zeros(10,engine.bone)
            a['f0']=[engine.encode(k) for k in names for _ in range(2)]
            a['f1']=[0,12]*5
            a['f3'][:,3]=1
            a['f3'][1::2]=engine.turn(np.array([[.2,0.,.2],[.84,.1,0.],[0.,.5,.2],[-1.,0.,.1],[.3,.1,.4]]))
            a['f4'][:,:16]=[20]*8+[107]*8
            logs=[]
            out=engine.bake_twist(a,rig,logs)
            self.assertEqual(len(logs),2)
            self.assertEqual(len(out),65)
            self.assertIs(engine.bake_twist(out,rig,[]),out)
            def palm(rows):
                q=np.array([0.,0.,0.,1.])
                for name in names:
                    keys=rows[rows['f0']==engine.encode(name)]
                    q=engine.mul(q,engine.sample(keys,np.arange(13))[1])
                return q
            np.testing.assert_allclose(palm(a),palm(out),atol=2e-6)
            for name in names[1::2]:
                np.testing.assert_array_equal(out['f3'][out['f0']==engine.encode(name),:3],0)

    def test_54_bullet_export_isolation(self):
        import physics
        args=dict(DEMO_FILES,params=dict(kind='both'))
        plain=preview.render(args)
        self.assertFalse(plain['error'])
        clean=fit.export(args)
        args['params'].update(physics=True,physicsSteps=2,physicsGravity=9.8,physicsWarmup=6,physicsFloor=True)
        result=preview.render(args)
        self.assertFalse(result['error'])
        self.assertIn('60 Hz',result['stats']['log'][-1])
        self.assertNotEqual(result['motion'],plain['motion'])
        self.assertEqual(result['oldMotion'],plain['oldMotion'])
        self.assertEqual(result['after'],plain['after'])
        checked=fit.export(args)
        for name in ['镜头.vmd','动作.vmd']:
            self.assertEqual((Path(clean['folder'])/name).read_bytes(),(Path(checked['folder'])/name).read_bytes())
        hits=physics.simulate.cache_info().hits
        args['params']['zoom']=1.1
        self.assertEqual(preview.render(args)['motion'],result['motion'])
        self.assertEqual(physics.simulate.cache_info().hits,hits+1)
        physics.simulate.cache_clear()
        self.assertEqual(preview.render(args)['motion'],result['motion'])
        wire=preview.render(dict(args,quality='skeleton'))
        self.assertIn('骨架',wire['error'])
        self.assertEqual(wire['motion'],plain['motion'])

    def test_55_worker_validation_and_fallback(self):
        import physics
        from unittest.mock import patch
        model=pmxio.load(DEMO_FILES['target'])
        vmd=v.load(DEMO_FILES['motion'])
        for options in [dict(steps=0),dict(steps=3),dict(steps=True),dict(warmup=-1),
                        dict(warmup=61),dict(gravity=math.nan),dict(gravity=31),dict(floor='yes')]:
            with self.assertRaises(ValueError):physics.simulate(model,vmd,**options)
        long=vmd.copy()
        long.bones['f1'][0]=3601
        with self.assertRaisesRegex(ValueError,'预算'):physics.simulate(model,long)
        args=dict(DEMO_FILES,params=dict(kind='both',physics=True))
        for result in (OSError(),physics.subprocess.TimeoutExpired('physics',20)):
            physics.simulate.cache_clear()
            with patch.object(physics.subprocess,'run',side_effect=result):
                failed=preview.render(args)
                self.assertIn('物理预览已跳过',failed['error'])
                expected=preview.render(dict(args,params=dict(kind='both')))
                self.assertEqual(failed['motion'],expected['motion'])
                self.assertEqual(failed['after'],expected['after'])
        disabled=preview.render(dict(args,params=dict(kind='motion',physics=True,physicsWarmup=61)))
        self.assertIn('预热',disabled['error'])

    def test_56_pmx_edge_data(self):
        model=pmxio.load(DEMO_FILES['target'])
        factors=np.frombuffer(model.edge_scale(),'<f4')
        self.assertEqual(len(factors),model.nv)
        starts=np.frombuffer(model.vertex_offsets,'<u4')
        for k in (0,1,len(starts)//2,len(starts)-1):
            end=int(starts[k+1]) if k+1<len(starts) else model.face_at-4
            self.assertEqual(factors[k],struct.unpack_from('<f',model.data,end-4)[0])
        for profile in ['lite','auto','quality']:
            path=preview.load_mesh(dict(DEMO_FILES,quality=profile))
            meta=json.loads((HOME/'preview'/path).read_text('utf8'))
            geom=(HOME/'preview'/meta['file']).read_bytes()
            self.assertEqual(geom,model.mesh()+(b'' if profile=='lite' else model.edge_scale()))
            self.assertTrue(all(len(m['shade'])==12 for m in meta['mats']))
            self.assertEqual([m['shared'] for m in meta['mats']],model.shared_toon)

    def test_57_ik_switch_and_post_grant(self):
        from types import SimpleNamespace
        from rigpose import Pose,constrained
        bones=[['pivot',-1,0.,0.,0.],['tip',0,1.,0.,0.],['goal',-1,0.,1.,0.],
               ['helper',-1,0.,0.,0.],['sleeve',3,1.,0.,0.],['offset',-1,0.,0.,0.]]
        rig=SimpleNamespace(bones=bones,grants=[(3,0,1,256,1),(5,2,.5,512,2)],
                            iks=[(2,1,5,2.,[(0,[])])])
        doc=v.Vmd()
        doc.arr[0]=np.zeros(1,v.bone)
        doc.bones['f0'][0]=b'goal';doc.bones['f2'][0]=[0,1,0];doc.bones['f3'][0,3]=1
        doc.iks=[(f,struct.pack('<BI20sB',1,1,b'goal',on)) for f,on in [(1,0),(2,1)]]
        pose=Pose(rig,doc,[4,5],3)
        np.testing.assert_allclose(pose.world(4)[0],[[0,1,0],[1,0,0],[0,1,0]],atol=1e-6)
        np.testing.assert_allclose(pose.world(5)[0],[[0,.5,0]]*3,atol=1e-6)
        q=engine.turn(np.array([[-1.1,0.,0.],[.5,0.,0.]]))
        np.testing.assert_allclose(constrained(q,[-.8,0,0,-.02,0,0]),
            engine.turn(np.array([[-.8,0.,0.],[-.02,0.,0.]])),atol=1e-7)

    def test_58_physics_by_bone_id(self):
        import physics
        model=pmxio.Model(pmxio.load(DEMO_FILES['target']).data)
        motion=v.load(DEMO_FILES['motion'])
        base,n,_=physics.simulate(model,motion)
        self.assertGreaterEqual(n,2)
        ids={k for name,k in base.preview_ids.values()}
        model.bones=[list(b) for b in model.bones]
        for i in ids:model.bones[i][0]='长名称 / 髪の毛パーツＡ（同名）'
        physics.simulate.cache_clear()
        simulated,count,bad=physics.simulate(model,motion)
        self.assertEqual((count,bad),(len(ids),0))
        meta=json.loads((HOME/'preview'/preview.motion_data(simulated)).read_text('utf8'))
        self.assertEqual({row[2] for row in meta['tracks'] if len(row)==3},ids)
        self.assertTrue(all(row[0]==model.bones[row[2]][0] for row in meta['tracks'] if len(row)==3))
        self.assertFalse(hasattr(motion,'preview_ids'))

    def test_59_light_and_shadow_channels(self):
        a=casecopy('灯光和自阴影')
        camera=v.load(a['camera']).copy()
        camera.arr[3]=np.zeros(3,v.LIGHT)
        camera.arr[3]['f0']=[10,0,10]
        camera.arr[3]['f1']=[[1,0,0],[0,1,0],[0,0,1]]
        camera.arr[3]['f2'][:]=[-.5,-1,.5]
        camera.arr[4]=np.zeros(0,v.SHADOW)
        Path(a['camera']).write_bytes(camera.checked())
        m=v.load(a['motion']).copy()
        m.arr[4]=np.zeros(3,v.SHADOW)
        m.arr[4]['f0']=[0,10,20];m.arr[4]['f1']=[1,0,2]
        Path(a['motion']).write_bytes(m.checked())
        r=preview.render(a)
        self.assertFalse(r['error'])
        def keys(name,width):
            return np.fromfile(HOME/'preview'/r[name],dtype='<f4').reshape(-1,width)
        np.testing.assert_allclose(keys('light',7),[[0,0,1,0,-.5,-1,.5],[10,0,0,1,-.5,-1,.5]])
        np.testing.assert_allclose(keys('shadow',2),[[0,1],[10,0],[20,2]])
        exported=v.load(file(fit.export(a),'.vmd'))
        self.assertEqual(exported.arr[3].tobytes(),camera.arr[3].tobytes())

    def test_60_frequency_and_warmup(self):
        import physics
        model=pmxio.load(DEMO_FILES['target'])
        doc=v.load(DEMO_FILES['motion'])
        motions=[]
        for rate in (1,2,4):
            out,n,bad=physics.simulate(model,doc,rate,0,9.8,False)
            self.assertEqual(out.end,doc.end)
            self.assertEqual(bad,0)
            tracks=out.bones[-n*(doc.end+1):]
            self.assertTrue(np.all(np.isfinite(tracks['f2'])))
            np.testing.assert_allclose(np.linalg.norm(tracks['f3'],axis=1),1.,atol=1e-5)
            motions.append(tracks.tobytes())
        self.assertEqual(len(set(motions)),3)

    def test_61_no_camera_physics(self):
        args=dict(DEMO_FILES,camera='',params=dict(physics=True,kind='camera'))
        r=preview.render(args)
        self.assertFalse(r['error'])
        self.assertIsNone(r['stats'])
        self.assertIn('60 Hz',r['physicsInfo'])
        self.assertNotEqual(r['oldMotion'],r['motion'])
        with self.assertRaises(ValueError):fit.export(args)
        args['params']['kind']='motion'
        self.assertTrue(preview.render(args)['stats'])
        self.assertTrue(file(fit.export(args),'.vmd').is_file())

    def test_62_target_header(self):
        a=casecopy('角色名兼容')
        doc=v.load(a['motion']).copy()
        doc.header=doc.header[:30]+v.fixed('source',20)
        Path(a['motion']).write_bytes(doc.checked())
        out=fit.retarget(dict(a,params=dict(kind='motion')))[2]
        self.assertEqual(out.name,pmxio.load(a['target']).name)
        self.assertEqual(v.load(a['motion']).name,'source')
        self.assertEqual(fit.retarget(a)[2].name,'source')


    def test_63_bullet_locked_axes(self):
        import physics
        # One fixed body and a small decoration joined at the same pivot.
        # The lock starts exactly satisfied, so gravity should never open it.
        class Rig:
            bones=[['head',-1,0.,10.,0.],['charm',0,0.,10.,0.]]
            grants=[];iks=[]
            ids=[1]*8
            physics_offset=0
            rigid=2
            joint=1
            data=b''.join(struct.pack('<IIbBHB14fB',0,0,i,0,0,0,.3,1,1,0,10,0,
                    0,0,0,1,.5,.5,0,.5,i) for i in (0,1))
            data+=struct.pack('<IIIBbb24f',1,0,0,0,0,1,0,10,0,*([0]*21))
        doc=v.Vmd()
        doc.arr[0]=np.zeros(2,v.bone)
        doc.bones['f0']=b'head'
        doc.bones['f1']=[0,90]
        doc.bones['f3'][:,3]=1
        for rate in (1,2,4):
            motion,n,failed=physics.simulate(Rig(),doc,rate)
            self.assertEqual((n,failed),(1,0))
            self.assertFalse(motion.split_fast)
            offset=motion.bones[-91:]['f2']
            self.assertLess(abs(offset).max(),1e-4)
            self.assertLess(abs(np.diff(offset,axis=0)).max(),1e-5)

        # A tiny radius should activate the extra half-step only in fast
        # mode under gravity. Preserve floor-off and frame count.
        small=Rig()
        raw=bytearray(small.data)
        struct.pack_into('<f',raw,struct.calcsize('<IIbBHB14fBIIbBHB'),.05)
        small.data=bytes(raw)
        for rate,gravity,split in [(1,9.8,True),(1,0,False),(2,9.8,False)]:
            motion,_,_=physics.simulate(small,doc,rate,6,gravity,False)
            self.assertEqual(motion.split_fast,split)
            self.assertEqual(motion.end,doc.end)
            self.assertLess(abs(motion.bones[-91:]['f2']).max(),1e-4)

if __name__=='__main__':
    try:unittest.main(verbosity=2)
    finally:temp.cleanup()

