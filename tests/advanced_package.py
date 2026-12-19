"""Run against the saved double jump example with -Y and a clean Blender process."""
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import bpy,sys
root=Path(__file__).resolve().parents[1]
with TemporaryDirectory() as tmp:
    with ZipFile(root/'motion_tools-0.18.0.zip') as z:
        z.extractall(Path(tmp)/'motion_tools')
    sys.path.insert(0,tmp)
    import motion_tools as addon
    from motion_tools import advanced as a, dynamics as d
    addon.register()
    c=bpy.context
    s=c.scene
    r=c.object
    ad=r.animation_data
    assert ad.action.name=='Double jump | Corrected'
    saved=a.measure(c,r)
    ad.action=source=bpy.data.actions['Double jump | Draft']
    s.frame_set(19,subframe=.25)
    count=len(bpy.data.actions)
    def restored():
        assert ad.action==source and len(bpy.data.actions)==count
        assert not r.mt_advanced.trial and not r.mt_advanced.paths
        assert s.frame_current_final==19.25
    def fail(*args):
        raise ValueError('Injected rejection')
    verify=a.verify
    a.verify=fail
    try:
        a.preview(c,r)
        raise AssertionError('Expected rejection')
    except ValueError as exc:
        assert str(exc)=='Injected rejection'
    finally:
        a.verify=verify
    restored()
    opt=r.mt_advanced
    opt.plants=opt.balance=opt.flight=False
    try:
        a.preview(c,r)
        raise AssertionError('Accepted no-op')
    except ValueError as exc:
        assert 'No verified improvement' in str(exc)
    restored()
    opt.plants=opt.balance=opt.flight=True
    result=a.preview(c,r)
    print(opt.summary)
    before,after=result['before'],result['after']
    assert result['flights']==[(12,30),(56,74)] and not a.flights(before[17:65],3)
    assert len(result['locks'])==6 and len(opt.paths)==89
    assert result['drift']>.021 and result['residual']<.0001
    assert result['settled']<result['impact'] and result['gain']>0
    assert d.outside(after)<d.outside(before)
    assert d.score(after)<d.score(before) and d.score(after)<=d.score(saved)+1e-5
    assert 0<result["carry"]<opt.carry and 0<result["rotation"]<6.1
    assert result["quality"][1]>.9
    assert all(x.pose.feet==y.pose.feet for x,y in zip(before,after))
    assert after[31].pose.center.z<before[31].pose.center.z
    op=bpy.ops.motion_tools.advanced
    assert op(mode='CANCEL')=={'FINISHED'}
    restored()
    assert op(mode='PREVIEW')=={'FINISHED'}
    assert op(mode='KEEP')=={'FINISHED'}
    assert len(bpy.data.actions)==count+1 and source.use_fake_user and ad.action.use_fake_user
    assert not opt.trial and not s.mt_physics.show
    bpy.ops.wm.open_mainfile(filepath=str(root/'Zero-Point-Balance.blend'))
    r=c.object
    r.animation_data.action=bpy.data.actions['Lean | Draft']
    result=a.preview(c,r)
    print(r.mt_advanced.summary)
    assert not result['flights'] and d.outside(result['after'])==0
    a.finish(c,r,False)
    addon.unregister()
    print('PASS double jump, contact, response, rollback, keep, balance')
