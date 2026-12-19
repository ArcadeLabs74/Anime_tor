"""Test the built extension against the saved Jump actions, with no file writes."""
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import sys
import bpy
from mathutils import Vector as V

root=Path(__file__).resolve().parents[1]
with TemporaryDirectory() as tmp:
    with ZipFile(root/'motion_tools-0.19.0.zip') as z:
        z.extractall(Path(tmp)/'motion_tools')
    sys.path.insert(0,tmp)
    import motion_tools as addon
    from motion_tools import physics as ph
    addon.register()
    c=bpy.context
    s=c.scene
    cfg=s.mt_physics
    rig=c.object
    ad=rig.animation_data
    run=bpy.ops.motion_tools.physics
    assert ad.action.name=='Jump | Gravity corrected'
    assert (cfg.start,cfg.end)==(13,31)
    assert cfg.show
    assert run(mode='ARC')=={'FINISHED'}
    corrected=ph.cached(s,rig,cfg)
    assert corrected['change']<1e-4
    print('PASS reopened corrected action. Max error BU',corrected['change'])
    ad.action=bpy.data.actions['Jump | Draft']
    assert ph.cached(s,rig,cfg) is None
    cfg.start,cfg.end=1,45
    s.frame_set(8,subframe=.25)
    assert run(mode='SCAN')=={'FINISHED'}
    data=ph.cached(s,rig,cfg)
    assert data['runs']==[(1,13,'Inside support'),(14,30,'No contact'),(31,45,'Inside support')],data['runs']
    assert all(len(pt.parts)==14 for pt in data['points'])
    assert abs(s.frame_current_final-8.25)<1e-6
    print('PASS source support intervals, mass points and time restoration',data['runs'])
    cfg.floor=.2
    assert ph.analyze(rig,cfg).state=='Below floor'
    assert ph.cached(s,rig,cfg) is None
    cfg.floor=0
    center=ph.mass(rig,cfg)[0]
    cfg.head=25
    assert ph.mass(rig,cfg)[0].z>center.z
    cfg.head=8
    poly=ph.hull([V((x,y)) for x,y in [(0,0),(1,1),(1,0),(0,1),(.3,.3),(0,0)]])
    assert len(poly)==4
    assert abs(ph.margin(poly,V((.5,.5)))-.5)<1e-6
    assert abs(ph.margin(poly,V((4,5)))+5)<1e-6
    assert ph.margin(poly[:2],V((0,0))) is None
    print('PASS signed margin, degenerate contacts, weighting and below-floor detection')
    a,b=V((0,0,1)),V((1.5,0,1.3))
    for fps in (24,30,60):
        t=(fps//2)/fps
        assert (ph.flight(a,b,t,9.81,0)-a).length<1e-6
        assert (ph.flight(a,b,t,9.81,1)-b).length<1e-6
        assert abs(ph.flight(a,b,t,9.81,.5).z-(1.15+9.81*.25/8))<1e-6
        u,top=ph.apex(a,b,t,9.81)
        assert abs(u-(.5+.3/(9.81*.25)))<1e-6 and top.z>b.z
    cfg.scene_gravity=False
    s.unit_settings.scale_length=.01
    assert abs(ph.gravity(s,cfg)-981)<.001
    s.unit_settings.scale_length=1
    cfg.scene_gravity=True
    s.gravity.x=1
    try:
        ph.gravity(s,cfg)
    except ValueError:
        pass
    else:
        raise AssertionError('Horizontal gravity accepted')
    s.gravity.x=0
    cfg.start,cfg.end=13,31
    for fps,base in [(24,1),(30,1.001),(60,1)]:
        s.render.fps,s.render.fps_base=fps,base
        result=ph.scan(c,rig,cfg,True)
        assert abs(result['seconds']-18*base/fps)<1e-6
    s.render.fps,s.render.fps_base=30,1
    print('PASS different heights, apex, 24 / 29.97 / 60 FPS, unit conversion and gravity validation')
    def poses():
        output={}
        for f in range(1,46):
            s.frame_set(f)
            output[f]=[p.matrix.copy() for p in rig.pose.bones]
        return output
    old=ad.action
    before=poses()
    s.frame_set(22,subframe=.5)
    assert run(mode='ARC')=={'FINISHED'}
    preview=ph.cached(s,rig,cfg)
    assert .23<preview['change']<.25
    assert abs(preview['seconds']-.6)<1e-6
    assert run(mode='APPLY')=={'FINISHED'}
    assert ad.action!=old and old.use_fake_user and s.frame_current_final==22.5
    after=poses()
    maximum=0
    for f in range(1,46):
        offset=preview['arc'][f-13]-preview['source'][f-13] if 13<f<31 else V()
        for bone,matrix,target in zip(rig.pose.bones,before[f],after[f]):
            matrix.translation+=offset
            deviation=max(abs(x-y) for row1,row2 in zip(matrix,target) for x,y in zip(row1,row2))
            if deviation>.0005 and f in (1,13,18,22,31,45):
                print(f,bone.name,deviation,tuple(target.translation-matrix.translation),tuple(offset))
            maximum=max(maximum,deviation)
    print('Max matrix deviation',maximum,flush=True)
    assert maximum<.0005
    assert ph.scan(c,rig,cfg,True)['change']<1e-4
    ad.action=old
    s.frame_set(22)
    assert (ph.analyze(rig,cfg).center-preview['source'][9]).length<1e-5
    print('PASS all 79 bones across 45 frames including outside interval, source intact')
    # Force a verification error after baking and ensure the copy is discarded.
    count=len(bpy.data.actions)
    real=ph.mass
    def fault(ev,config):
        center,parts=real(ev,config)
        return center+V((0,0,.05)),parts
    ph.mass=fault
    try:
        ph.apply_jump(c,rig,cfg,preview)
    except ValueError as exc:
        assert 'restored' in str(exc)
    else:
        raise AssertionError('Failed verification accepted')
    finally:
        ph.mass=real
    assert len(bpy.data.actions)==count and ad.action==old
    addon.unregister()
    assert not hasattr(bpy.types.Scene,'mt_physics')
    print('PASS rollback and cleanup')
