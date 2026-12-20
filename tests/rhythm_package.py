"""Check the packaged operator, contacts and phase-matched motion descriptors."""
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import math,sys,json,bpy,numpy as np
root=Path(__file__).resolve().parents[1]
tmp=TemporaryDirectory()
with ZipFile(root/'motion_tools-0.21.0.zip') as z:
    z.extractall(Path(tmp.name)/'motion_tools')
sys.path.insert(0,tmp.name)
import motion_tools as addon
from motion_tools import natural as nat
addon.register()
c=bpy.context
out={}

def load(file,prefix):
    with bpy.data.libraries.load(str(root/file)) as (src,dst):
        dst.actions=[next(a for a in src.actions if a.startswith(prefix))]
    return dst.actions[0]

def sample(action,reference=False):
    r.animation_data.action=action
    state=None
    rows=[]
    flags=[]
    drift=[]
    last={}
    turns=[]
    for i in range(1,s.frame_end+1):
        t=i
        if reference:
            if kind=='Jump':
                t=np.interp(i,[1,8,13,31,36,45],[1,16,25,42,49,71])
            elif kind=='Walk':
                t=i+16
            else:
                t=np.interp(i,[1,11,21,31,41],[5,10,21,32,41])
        s.frame_set(int(t),subframe=float(t-int(t)))
        e=r.evaluated_get(c.evaluated_depsgraph_get())
        pb=e.pose.bones
        if not reference:
            state=addon.joints.check(e,state,wrists=True)
            ground=nat.ground_at(c,e,r.mt_natural)
            sites=list(nat.ph.soles(e,s.mt_physics))
        row=[]
        for side in 'lr':
            def bone(part):
                return pb[part+'_'+side]
            def bend(a,b):
                return math.degrees(bone(a).vector.angle(bone(b).vector))
            row.append([*(bone('hand').head-bone('upperarm').head),
                        bend('upperarm','lowerarm'),bend('thigh','calf'),
                        math.degrees(math.atan2(-bone('foot').vector.z,bone('foot').vector.xy.length))])
            if not reference:
                pts=[p for k,p in sites if k==side]
                z=[nat.gap(p,ground,s.mt_physics) for p in pts]
                assert min(z)>=-.001
                flags.append(min(z)<=s.mt_physics.tolerance)
                q=bone('hand').matrix.to_quaternion()
                if side in last:
                    prev,h,old=last[side]
                    turns.append(math.degrees(2*math.acos(min(1,abs(old.dot(q))))))
                    # Same material point within 3 mm of the floor in both samples.
                    for a,b,u,v in zip(prev,pts,h,z):
                        if max(u,v)<.003:
                            drift.append((a-b).xy.length)
                last[side]=pts,z,q
        rows.append(row)
    return np.array(rows),flags,max(drift,default=0),max(turns,default=0)

for kind,code in [('Walk','02_01'),('Run','02_03'),('Jump','02_04')]:
    bpy.ops.wm.open_mainfile(filepath=str(root/f'Zero-Point-Rhythm-{kind}.blend'))
    r=c.object
    s=c.scene
    trial=r.animation_data.action
    assert r.mt_natural.coordinated
    old=load('Zero-Point-Natural-'+kind+'.blend',kind+' | Natural')
    cmu=load('Zero-Point-CMU-Library-017.blend','CMU '+code)
    ref=sample(cmu,True)[0]
    before=sample(old)
    after=sample(trial)
    assert before[1]==after[1]
    for label,section in [(kind,slice(None))]+([('Landing',slice(30,None))] if kind=='Jump' else []):
        out[label]={}
        for name,(rows,_,drift,turn) in [('previous',before),('coordinated',after)]:
            d=(rows-ref)[section]
            out[label][name]=dict(wrist_BU=float(np.linalg.norm(d[:,:,:3],axis=2).mean()),
                elbow_deg=float(abs(d[:,:,3]).mean()),knee_deg=float(abs(d[:,:,4]).mean()),
                foot_pitch_deg=float(abs(d[:,:,5]).mean()))
            if label!='Landing':
                out[label][name].update(max_contact_xy_step_BU=drift,max_hand_step_deg=turn)
        print(label,out[label],flush=True)
    source=bpy.data.actions[{'Walk':'Walk | Locomotion','Run':'Run | Corrected','Jump':'Jump | Gravity corrected'}[kind]]
    r.animation_data.action=source
    s.frame_set(6)
    assert bpy.ops.motion_tools.natural()=={'FINISHED'}
    assert r.animation_data.action!=source and s.frame_current==6
    assert np.allclose(sample(r.animation_data.action)[0],after[0],atol=.005)
    r.animation_data.action=source
    # Force a rejection after the trial was created and verify rollback.
    count=len(bpy.data.actions)
    check=addon.joints.check
    def reject(*args,**kwargs):
        raise ValueError('forced rejection')
    addon.joints.check=reject
    try:
        nat.polish(c,r)
        raise AssertionError('unexpected success')
    except ValueError as exc:
        assert 'forced rejection' in str(exc)
    finally:
        addon.joints.check=check
    assert r.animation_data.action==source and len(bpy.data.actions)==count
addon.unregister()
(root/'docs'/'rhythm-results.json').write_text(json.dumps(out,indent=2)+'\n')
print('PASS three packaged actions, rollback, sampled joint and contact checks')
