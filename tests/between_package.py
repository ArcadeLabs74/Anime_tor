"""Regression checks for two poses, action ownership, fallback and rollback."""
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import sys,bpy
from mathutils import Vector as V
root=Path(__file__).resolve().parents[1]
with TemporaryDirectory() as tmp:
    with ZipFile(root/'motion_tools-0.18.0.zip') as archive:
        archive.extractall(Path(tmp)/'motion_tools')
    sys.path.insert(0,tmp)
    import motion_tools as addon
    from motion_tools import between as bt
    addon.register()
    ctx=bpy.context
    rig=ctx.object
    ad=rig.animation_data
    s=ctx.scene
    opt=rig.mt_between
    run=bpy.ops.motion_tools.between
    def sample():
        result=[]
        for f in range(1,18):
            s.frame_set(f)
            p=rig.pose.bones
            result.append([p[n].head.copy() for n in bt.PRIMARY]+[v for _,v in bt.physics.soles(rig,s.mt_physics)])
        return result
    def err(p,q):
        return max((x-y).length for row,other in zip(p,q) for x,y in zip(row,other))
    assert ad.action.name=='Step | Learned'
    saved=sample()
    ad.action=bpy.data.actions['Step | Linear']
    linear=sample()
    ad.action=bpy.data.actions['Step | Two keys']
    original=ad.action
    before=sample()
    count=len(bpy.data.actions)
    s.frame_set(9,subframe=.25)
    assert run(mode='RANGE')=={'FINISHED'} and (opt.start,opt.end)==(1,17)
    assert run(mode='PREVIEW')=={'FINISHED'} and ad.action==opt.trial and opt.source==original
    assert s.frame_current_final==9.25 and '100%' in opt.summary
    new=sample()
    assert err(saved,new)<1e-5
    assert err(before[::16],new[::16])<1e-5
    assert new[8][3].z-linear[8][3].z>.10
    drift=max((p-q).length for row in new for p,q in zip(row[-6:],before[0][-6:]))
    assert drift<.0006
    print('PASS reopened action, endpoints, swing lift, planted foot drift',drift,flush=True)
    assert run(mode='CANCEL')=={'FINISHED'} and ad.action==original
    assert len(bpy.data.actions)==count and not opt.trial and err(sample(),before)<1e-6
    opt.mix=0
    assert run(mode='PREVIEW')=={'FINISHED'}
    eased=sample()
    diff=err(eased,new)
    assert diff>.00001
    print('Peak learned change versus same easing and lift',diff,flush=True)
    assert run(mode='CANCEL')=={'FINISHED'}
    opt.mix=1
    check=bt.check
    def fail(*args):
        raise bt.Rejected('forced rejection')
    bt.check=fail
    try:
        bt.generate(ctx,rig,opt)
        raise AssertionError('validation bypassed')
    except bt.Rejected:
        assert ad.action==original and len(bpy.data.actions)==count
    finally:
        bt.check=check
    assert run(mode='PREVIEW')=={'FINISHED'}
    trial=ad.action
    assert run(mode='KEEP')=={'FINISHED'} and not opt.trial and trial==ad.action
    assert trial.use_fake_user and original.use_fake_user
    bag=trial.layers[0].strips[0].channelbag(ad.action_slot)
    assert any(sum(k.type=='BREAKDOWN' for k in fc.keyframe_points)==15 for fc in bag.fcurves)
    try:
        bt.generate(ctx,rig,opt)
        raise AssertionError('Interior keys unprotected')
    except ValueError as exc:
        assert 'Interior' in str(exc)
    opt.replace=True
    assert run(mode='PREVIEW')=={'FINISHED'}
    assert err(sample(),saved)<1e-5
    assert run(mode='CANCEL')=={'FINISHED'} and ad.action==trial
    print('PASS preview cancel, action retention, rollback and key protection')
    addon.unregister()
