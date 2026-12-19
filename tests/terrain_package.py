"""Exercise terrain, collection contacts and cancellation on the packaged add-on."""
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import sys,bpy
root=Path(__file__).resolve().parents[1]
with TemporaryDirectory() as temp:
    with ZipFile(root/'motion_tools-0.18.0.zip') as z:
        z.extractall(Path(temp)/'motion_tools')
    sys.path.insert(0,temp)
    import motion_tools as addon
    from motion_tools import terrain as t, physics as ph
    addon.register()
    ctx=bpy.context
    s=ctx.scene
    rig=ctx.object
    ad=rig.animation_data
    opt=s.mt_terrain
    cfg=s.mt_physics
    def samples():
        out=[]
        for frame in range(1,66):
            s.frame_set(frame)
            pb=rig.pose.bones
            out.append([pb[n].tail.copy() for n in ('calf_l','calf_r','lowerarm_l','lowerarm_r')])
        return out
    assert ad.action.name=='Walk | Grounded'
    saved=samples()
    ad.action=bpy.data.actions['Walk | Flat']
    before=samples()
    old=ad.action
    count=len(bpy.data.actions)
    s.frame_set(18,subframe=.25)
    run=bpy.ops.motion_tools.terrain
    assert run(apply=False)=={'FINISHED'}
    assert ad.action==old and len(bpy.data.actions)==count and s.frame_current_final==18.25
    opt.distance=.01
    try:
        t.solve(ctx,rig,True)
        raise AssertionError('Expected missing terrain')
    except ValueError:
        assert len(bpy.data.actions)==count and ad.action==old and s.frame_current_final==18.25
    opt.distance=.6
    check=t.check
    def fail(*args):
        raise ValueError('trial rejected')
    t.check=fail
    try:
        t.solve(ctx,rig,True)
        raise AssertionError('Expected rollback')
    except ValueError as e:
        assert str(e)=='trial rejected' and ad.action==old and len(bpy.data.actions)==count
    finally:
        t.check=check
    assert run(apply=True)=={'FINISHED'} and ad.action!=old and old.use_fake_user
    after=samples()
    assert max((a-b).length for row,other in zip(after,saved) for a,b in zip(row,other))<1e-5
    assert max((a-b).length for row,other in zip(after,before) for a,b in zip(row[2:],other[2:]))<.0005
    assert max((after[i][1]-after[0][1]).length for i in range(17))<.0005
    assert after[64][1].z>before[64][1].z+.145
    soles=[p for side,p in ph.soles(rig,cfg) if side=='r']
    assert max(abs(p.z-(.11+(-p.y-1.1)*.1)) for p in soles)<.001
    print('PASS saved terrain walk, pinned hands and stance, slope rotation and rollback')
    addon.unregister()
