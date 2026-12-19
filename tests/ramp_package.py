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
    r=c.object
    s=c.scene
    opt=r.mt_advanced
    ad=r.animation_data
    assert opt.terrain and ad.action.name=='Double jump | Ramp'
    saved=a.measure(c,r)
    ad.action=source=bpy.data.actions['Double jump | Draft']
    s.frame_set(31,subframe=.25)
    count=len(bpy.data.actions)
    s.mt_terrain.distance=.01
    try:
        a.preview(c,r)
        raise AssertionError('Missing terrain accepted')
    except ValueError as error:
        assert 'terrain' in str(error).lower()
    assert s.frame_current_final==31.25 and ad.action==source and len(bpy.data.actions)==count
    s.mt_terrain.distance=2
    result=a.preview(c,r)
    print(opt.summary)
    assert result['terrain'][0]==110 and result['flights']==[(12,30),(56,74)]
    assert result['quality'][1]>.9 and result['rotation']>0
    assert d.score(result['after'])<d.score(result['before'])
    assert min(x.pose.clearance for x in result['after'])>=-.0006
    assert all(x.knees_ok for x in result['after'])
    assert max((x.pose.center-y.pose.center).length for x,y in zip(result['after'],saved))<.0001
    op=bpy.ops.motion_tools.advanced
    for f in [1,13,22,31,57,75,89]:
        s.frame_set(f)
        for action in [source,opt.trial]:
            assert op(mode='COMPARE')=={'FINISHED'}
            assert ad.action==action and s.frame_current==f
            sample,ground=addon.physics.live_sample(c,r)
            assert ground
            if action==opt.trial:
                assert (sample.center-saved[f-1].pose.center).length<.0001
    assert op(mode='CANCEL')=={'FINISHED'}
    assert len(bpy.data.actions)==count and ad.action==source
    bpy.ops.wm.open_mainfile(filepath=str(root/'Zero-Point-Terrain.blend'))
    r=c.object
    r.animation_data.action=bpy.data.actions['Walk | Flat']
    r.mt_advanced.terrain=True
    result=a.preview(c,r)
    print(r.mt_advanced.summary)
    assert result['terrain'][0]==70
    assert d.score(result['after'])<d.score(result['before'])
    assert min(x.pose.clearance for x in result['after'])>=-.0006
    assert op(mode='COMPARE')=={'FINISHED'}
    assert op(mode='KEEP')=={'FINISHED'} and r.animation_data.action==result['action']
    addon.unregister()
    print('PASS terrain jump, walk, live comparison, missing rays, keep and discard')
