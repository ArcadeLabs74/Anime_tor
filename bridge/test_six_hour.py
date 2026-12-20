"""Exercise the night runner without a live server or a production training run."""
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile
import numpy as np
import six_hour as job


class Service:
    def __init__(self):
        self.clock = 0
        self.interrupt = 7
        self.seeds = []
        self.rigs = []

    def start(self,local,info):
        self.rigs.append(Path(info['rig']).stem)

    def run(self,code,groups,seed,**kwargs):
        assert kwargs['targeted']==(job.partition(seed-job.NEW_SEED)=='train')
        if len(self.seeds)==self.interrupt:
            self.interrupt = -1
            raise KeyboardInterrupt
        if seed in self.seeds:
            raise AssertionError('A saved batch was repeated')
        self.seeds.append(seed)
        self.clock += 4
        rng = np.random.default_rng(seed)
        labels = np.array(groups)
        a = rng.normal(0,.3,(len(groups),job.N,3))
        a[:,0] = 0
        b = a.copy()
        b[:,7,0] += .08
        b[:,0,1] += .003
        mask = np.zeros((len(groups),job.N),bool)
        mask[:,7] = True
        rows = job.encode(a,b,mask)
        return dict(rows=rows.tolist(),group=labels.tolist())


def simulate(d):
    service = Service()
    for name in ['UE5_Manny','UE5_Quinn']:
        (d/(name+'.casc')).touch()
    with ExitStack() as stack:
        # An accelerated clock exercises both rig budgets and the exact cutoff.
        stack.enter_context(patch.object(job,'COLLECTION',240))
        stack.enter_context(patch.object(job.time,'monotonic',lambda:service.clock))
        stack.enter_context(patch.object(job.collect,'session',return_value=(service,dict(rig=str(d/'UE5_Manny.casc')))))
        stack.enter_context(patch.object(job.collect,'start',service.start))
        stack.enter_context(patch.object(job.collect,'stop',lambda local:None))
        stack.enter_context(patch.object(job.collect,'offline',lambda:None))
        try:
            job.capture(d,8765,0)
        except KeyboardInterrupt:
            pass
        else:
            raise AssertionError('Expected interruption')
        assert len(service.seeds)==7
        service.clock += 1000
        result = job.capture(d,8765,service.clock)
        assert 220<=result['seconds']<=240
        assert result['batches']==len(service.seeds)
        assert service.rigs==['UE5_Quinn','UE5_Quinn','UE5_Manny']
        assert job.capture(d,8765,service.clock)==result
    data,counts = job.new_data(d,result)
    assert set(counts)=={'UE5_Manny','UE5_Quinn'}
    assert len(data['test'][0])==32*((result['batches']+19)//20)
    assert len(data['validation'][0])==32*((result['batches']+18)//20)
    assert sum(len(v[0]) for v in data.values())==result['accepted']
    return data


def check_ik():
    rng=np.random.default_rng(1901)
    a=rng.normal(size=(128,17,3))
    b=a+rng.normal(0,.7,a.shape)
    # Every possible one-pin case, two free endpoints, and singular predictions.
    mask=np.zeros((len(a),17),bool)
    for i in (5,8,11,14):
        mask[:96,i:i+3]=np.eye(3,dtype=bool)[np.arange(96)%3]
    controls=job.encode(a,b,mask)[:,:job.X].reshape(-1,17,7)
    pred=rng.normal(size=a.shape)
    pred[96:]=-controls[96:,:,:3]
    delta=job.limb_ik.project(controls,pred).reshape(a.shape)
    assert np.isfinite(delta).all()
    assert np.array_equal(delta[mask],controls[:,:,3:6][mask])
    out=controls[:,:,:3]+delta
    for i in (5,8,11,14):
        bones=np.diff(out[:,i:i+3],axis=1)
        lengths=np.linalg.norm(bones,axis=-1)
        ref=np.linalg.norm(np.diff(controls[:,i:i+3,:3],axis=1),axis=-1)
        assert np.allclose(ref,lengths,atol=2e-6)
        bend=(bones[:,0]*bones[:,1]).sum(1)/lengths.prod(1)
        assert np.min(bend)>=np.cos(np.deg2rad(150 if i<11 else 140))-2e-5


def check_best(folder,rows):
    eligible=np.arange(256)
    train,validation=rows[:400],rows[400:450]
    focus=job.Focus(eligible,validation)
    p=job.network.initialize()
    bad={k:v.copy() for k,v in p.items()}
    bad['b4']+=5
    focus.select(p,1,0)
    state=focus.select(bad,2,0)
    restored=job.Focus(eligible,validation)
    job.save(folder/'best-test.npz',**state)
    with np.load(folder/'best-test.npz',allow_pickle=False) as z:
        restored.restore(z,2)
    assert restored.best[1]==1 and np.array_equal(restored.best[2]['b4'],p['b4'])
    aug=restored.augment(train,bad,123)
    assert len(aug)==len(train)+64
    # Verify that poses, active requests and responses were rotated together.
    extra=aug[len(train):]
    assert np.allclose(extra[:,3:job.X:7],extra[:,job.X::3]*extra[:,6:job.X:7])
    assert np.allclose(extra[:,4:job.X:7],extra[:,job.X+1::3]*extra[:,6:job.X:7])
    for key in ('direct','resume'):
        path=folder/key
        path.mkdir()
        if key=='resume':
            real_save=job.network.save
            def interrupt(*args,**kwargs):
                real_save(*args,**kwargs)
                raise InterruptedError()
            try:
                with patch.object(job.network,'save',interrupt):
                    job.network.fit(path,train,3,focus=job.Focus(eligible,validation))
            except InterruptedError:
                pass
        job.network.fit(path,train,3,focus=job.Focus(eligible,validation))
    with np.load(folder/'direct/checkpoint.npz') as a,np.load(folder/'resume/checkpoint.npz') as b:
        assert all(np.array_equal(a[k],b[k]) for k in a.files)


def smoke():
    with TemporaryDirectory() as tmp:
        d = Path(tmp)
        data = simulate(d)
        rows = data['train'][0]
        check_ik()
        check_best(d,rows)
        assert np.allclose(job.mirror(job.mirror(rows)),rows,atol=1e-5)
        previous = d/'previous'
        previous.mkdir()
        np.savez(previous/'autopose17.npz',**job.network.initialize())
        original_fit = job.network.fit
        original_body = job.reach.trainer['train']
        def small_body(cmu,live,**kwargs):
            random = np.random.default_rng(25).normal(0,.1,(640,47)).astype('f')
            return original_body(random,live=live,full_epochs=1)
        def small_fit(*args,**kwargs):
            return original_fit(*args,epochs=2,**kwargs)
        with patch.object(job.network,'fit',small_fit),patch.dict(job.reach.trainer,train=small_body):
            hashes = job.train(d,data,data,data,job.time.monotonic()+1000,previous)
        job.write(d/'COMPLETE.json',dict(hashes=hashes))
        job.verify(d)
        with ZipFile(d/'hand'/f'motion_tools-{job.HAND_VERSION}.zip') as z:
            assert f'version = "{job.HAND_VERSION}"'.encode() in z.read('blender_manifest.toml')
            assert 'blending.py' in z.namelist()
            assert 'multipose.py' in z.namelist()
        assert (d/'limb_ik.py').is_file()
        assert job.read(d/'validation.json')['selected_epoch'] in (1,2)
        assert set(job.read(d/'comparison.json'))=={'cmu','cascadeur','fresh'}
    print('PASS · interrupted batch recovery, cutoff, both rig slots, mirror, model exports and checksums')


if __name__=='__main__':
    smoke()
