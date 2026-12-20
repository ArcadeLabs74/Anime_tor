"""Exercise the packaged locomotion and pose sequence tools on Zero Point."""
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import bpy,sys
root=Path(__file__).resolve().parents[1]
with TemporaryDirectory() as tmp:
    with ZipFile(root/'motion_tools-0.21.0.zip') as z:
        z.extractall(Path(tmp)/'motion_tools')
    sys.path.insert(0,tmp)
    import motion_tools as addon
    from motion_tools import advanced as a, dynamics as d
    addon.register()
    from motion_tools import locomotion as g, posing
    from mathutils import Vector
    c=bpy.context
    r=c.object
    s=c.scene
    ad=r.animation_data
    opt=r.mt_gait
    count=len(bpy.data.actions)
    def sample():
        return d.measure(c,r,True,contacts=True,terrain=s.mt_terrain if opt.terrain else None)
    def angles():
        s.frame_set(15)
        return [(r.matrix_world@r.pose.bones[k].matrix).to_quaternion() for k in ('pelvis','spine_03')]
    for terrain in [True,False]:
        opt.terrain=terrain
        opt.stride=1 if terrain else .92
        s.mt_physics.end=65 if terrain else 41
        ad.action=bpy.data.actions['Walk | Locomotion' if terrain else 'Run | Corrected']
        expected=sample()
        rotated=angles()
        source=ad.action=bpy.data.actions['Walk | Grounded' if terrain else 'Run | Draft']
        delta=[x.rotation_difference(y).angle for x,y in zip(rotated,angles())]
        print('Pelvis and chest change',delta)
        assert min(delta)>.0001
        s.frame_set(17,subframe=.25)
        before,after,events,peak,gain=g.preview(c,r)
        print(r.mt_advanced.summary)
        assert s.frame_current_final==17.25
        for f in range(1,s.mt_physics.end+1):
            s.frame_set(f)
            for side in 'lr':
                bones=r.pose.bones
                thigh=bones['thigh_'+side]
                hip,knee,ankle=thigh.head,thigh.tail,bones['calf_'+side].tail
                axis=(ankle-hip).normalized()
                assert (knee-hip-axis*(knee-hip).dot(axis)).y<-.01,(side,f)
                assert bones['hand_'+side].vector.angle(bones['lowerarm_'+side].vector)<.01,(side,f)
        s.frame_set(17,subframe=.25)
        assert s.frame_current_final==17.25 and len(events)==4
        assert [i+1 for i,_ in events]==([17,33,49,65] if terrain else [13,23,33,41])
        assert g.forecast(events)[1:]==((80,'L') if terrain else (50,'L'))
        assert d.score(after)<d.score(before) and d.outside(after)<=d.outside(before)
        assert g.corridor(after,events)[1]<g.corridor(before,events)[1]
        assert max((a.pose.center-b.pose.center).length for a,b in zip(after,expected))<.0001
        assert all(x.pose.feet==y.pose.feet for x,y in zip(before,after))
        assert peak<.0005 and 0<gain<=1
        if terrain:
            assert all(x.knees_ok and x.pose.clearance>=-.0006 for x in after)
        else:
            assert sum(x.pose.state=='No contact' for x in after)==9
            assert (after[-1].pose.center-after[0].pose.center).length<(before[-1].pose.center-before[0].pose.center).length
        a.finish(c,r,False)
        assert ad.action==source and len(bpy.data.actions)==count and not opt.landings
    verify=g.verify
    def fail(*args):
        raise ValueError('Test failure')
    g.verify=fail
    try:
        g.preview(c,r)
        raise AssertionError('Expected rejection')
    except ValueError as exc:
        assert str(exc)=='Test failure'
    finally:
        g.verify=verify
    assert len(bpy.data.actions)==count and ad.action==source and s.frame_current_final==17.25
    opt.speed=1.05
    opt.stride=1
    assert bpy.ops.motion_tools.gait()=={'FINISHED'}
    assert bpy.ops.motion_tools.advanced(mode='KEEP')=={'FINISHED'}
    assert source.use_fake_user and len(bpy.data.actions)==count+1
    bpy.ops.wm.open_mainfile(filepath=str(root/'Zero-Point-Auto-Pose.blend'))
    r=c.object
    s=c.scene
    s.frame_set(1)
    count=len(bpy.data.actions)
    original=r.animation_data.action
    fake=original.use_fake_user
    for cancel in (True,False):
        s.frame_set(1)
        seq=posing.PoseSequence(posing.Solve.configured(c))
        for f in (1,5,9):
            s.frame_set(f)
            solve=posing.Solve.configured(c)
            solve.preview(c,Vector((.01,.005,.01)),.35,.65)
            seq.key(c,solve)
            assert len(bpy.data.actions)==count+1
        if cancel:
            seq.rollback(c)
            assert len(bpy.data.actions)==count and r.animation_data.action==original
            assert original.use_fake_user==fake and s.frame_current==1
        else:
            assert original.use_fake_user and r.animation_data.action==seq.pending
    addon.unregister()
    print('PASS walking, running, forecast, speed, rollback and continuous poses')
