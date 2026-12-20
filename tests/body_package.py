"""Test coordinated reach from the packaged extension on both hands."""
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
from statistics import median
from time import perf_counter
from mathutils import Vector as V
import sys,bpy,numpy as np
root=Path(__file__).resolve().parents[1]
with TemporaryDirectory() as tmp:
    with ZipFile(root/'motion_tools-0.21.0.zip') as archive:
        archive.extractall(Path(tmp)/'motion_tools')
    sys.path.insert(0,tmp)
    if '--' in sys.argv:
        sys.path.insert(0,sys.argv[-1])
    import motion_tools as addon
    from motion_tools import body
    from motion_tools.posing import Solve,COG,SPINE,LIMBS
    addon.register()
    ctx=bpy.context
    rig=ctx.object
    ad=rig.animation_data
    s=ctx.scene
    pb=rig.pose.bones
    assert ad.action.name=='Compare | Coordinated' and s.mt_pose.coordinated
    engine=body.model()
    if '--' in sys.argv:
        assert engine.runtime is not None
    def pose():
        return [pb[l].tail.copy() for _,l in LIMBS.values()]+[pb[COG].head.copy(),
               pb['spine_03'].tail.copy()]+[pb[n].head.copy() for n in ('lowerarm_l','lowerarm_r','calf_l','calf_r')]
    def error(a,b):
        return max((x-y).length for x,y in zip(a,b))
    s.frame_set(13)
    saved=pose()
    ad.action=bpy.data.actions['Compare | Geometry']
    s.frame_set(13)
    assert error(saved[:4],pose()[:4])<.0005
    assert error(saved[4:],pose()[4:])>.001
    ad.action=bpy.data.actions['Compare | Stance']
    original=ad.action
    s.frame_set(13)
    base=pose()
    times=[]
    peak=0.
    jump=0.
    for key,sign in [('CTRL_arm_ik_r',-1),('CTRL_arm_ik_l',1)]:
        assert bpy.ops.motion_tools.select_control(target=key)=={'FINISHED'}
        solver=Solve.configured(ctx)
        prev=base
        for i in range(1,61):
            delta=V((.04*sign,-.12,.19))*(i/60)
            start=perf_counter()
            solver.preview(ctx,delta,.35,.65)
            times.append((perf_counter()-start)*1000)
            assert solver.proposal_status=='suggested',solver.proposal_status
            now=pose()
            jump=max(jump,error(prev[4:],now[4:]))
            prev=now
            for j,k in enumerate(LIMBS):
                peak=max(peak,(now[j]-base[j]-(delta if key==k else V())).length)
        assert solver.upper.angle>1e-4 and any(abs(a)>1e-4 for a in solver.turns)
        solver.preview(ctx,(.01,-.01,.01),.35,.65)
        solver.preview(ctx,delta,.35,.65)
        assert error(prev,pose())<1e-5
        solver.restore(ctx)
        assert error(base,pose())<1e-5 and ad.action==original
    print('Median ms',median(times),'max pin error',peak,'max joint step',jump,flush=True)
    assert peak<.0005 and jump<.02
    assert not s.mt_pose.learned_knees
    delta=(.04,-.12,.19)
    solver.preview(ctx,delta,.35,.65)
    assert not any(solver.turns[2:])
    solver.restore(ctx)
    s.mt_pose.learned_knees=True
    swivel=Solve.configured(ctx)
    swivel.preview(ctx,delta,.35,.65)
    assert any(abs(t)>1e-5 for t in swivel.turns[2:])
    swivel.restore(ctx)
    s.mt_pose.learned_knees=False
    assert error(base,pose())<1e-5
    for field,value in [('anchors',np.ones_like(engine.anchors)*100),('infer',lambda x:np.full(13,np.nan))]:
        old=getattr(engine,field)
        setattr(engine,field,value)
        try:
            solver.preview(ctx,delta,.35,.65)
            assert solver.proposal_status.startswith('fallback'),solver.proposal_status
            assert solver.upper.angle<1e-5 and all(t==0 for t in solver.turns)
        finally:
            setattr(engine,field,old)
            solver.restore(ctx)
    assert bpy.ops.motion_tools.auto_pose(delta=delta)=={'FINISHED'}
    assert ad.action!=original and original.use_fake_user
    s.frame_set(1)
    s.frame_set(13)
    assert error(saved,pose())<.0001
    print('PASS coordinated torso, pole controls, pinning, fallback, repeatability and saved action',flush=True)
    addon.unregister()
