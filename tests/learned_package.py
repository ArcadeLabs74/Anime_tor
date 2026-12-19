"""Test the packaged learned mode with either backend in a clean process."""
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
from statistics import median
from time import perf_counter
from mathutils import Vector as V
import sys,bpy
root=Path(__file__).resolve().parents[1]
with TemporaryDirectory() as temp:
    with ZipFile(root/'motion_tools-0.18.0.zip') as z:
        z.extractall(Path(temp)/'motion_tools')
    sys.path.insert(0,temp)
    if '--' in sys.argv:
        sys.path.insert(0,sys.argv[-1])
    import motion_tools as addon
    from motion_tools.posing import Solve,COG,LIMBS
    from motion_tools import learned
    addon.register()
    engine=learned.backend()
    print('Backend',engine.label,flush=True)
    if '--' in sys.argv:
        assert engine.label=='ONNX CPU'
    ctx=bpy.context
    rig=ctx.object
    s=ctx.scene
    cfg=s.mt_pose
    pb=rig.pose.bones
    ad=rig.animation_data
    def take(name):
        ad.action=bpy.data.actions['Compare | '+name]
        s.frame_set(13)
        return [pb[l].tail.copy() for _,l in LIMBS.values()]+[pb[COG].head.copy()]
    a,b=take('Geometry'),take('Learned')
    assert max((p-q).length for p,q in zip(a[:-1],b[:-1]))<.0005
    assert (a[-1]-b[-1]).length>.01
    pose=take('Stance')
    original=ad.action
    delta=V((.04,-.12,.19))
    cfg.learned=True
    cfg.strength=1
    assert bpy.ops.motion_tools.auto_pose(delta=delta)=={'FINISHED'}
    assert ad.action!=original and original.use_fake_user
    assert (pb[COG].head-b[-1]).length<1e-5
    take('Stance')
    solver=Solve.configured(ctx)
    shift,_=solver.solve(V((.33,0,0)),.35,.65)
    assert solver.proposal_status.startswith('fallback')
    class Broken:
        label='unavailable'
        def run(self,x):
            raise RuntimeError('engine unavailable')
    real=learned.backend
    learned.backend=lambda: Broken()
    try:
        solver.preview(ctx,delta,.35,.65)
        assert solver.proposal_status.startswith('fallback')
        assert (pb[COG].head-a[-1]).length<1e-5
    finally:
        learned.backend=real
        solver.restore(ctx)
    for enable in (False,True):
        cfg.learned=enable
        timings=[]
        peak=0
        jumps=[]
        for target in ('CTRL_arm_ik_l','CTRL_arm_ik_r'):
            assert bpy.ops.motion_tools.select_control(target=target)=={'FINISHED'}
            solver=Solve.configured(ctx)
            previous=pb[COG].head.copy()
            for i in range(1,61):
                d=delta*i/60
                if target.endswith('r'):
                    d.x=-d.x
                start=perf_counter()
                solver.preview(ctx,d,.35,.65)
                timings.append(1000*(perf_counter()-start))
                assert solver.proposal_status==('suggested' if enable else 'geometric')
                for k,(_,l) in LIMBS.items():
                    err=(pb[l].tail-solver.tips[k]-(d if k==target else V())).length
                    peak=max(peak,err)
                jumps.append((pb[COG].head-previous).length)
                previous=pb[COG].head.copy()
            solver.restore(ctx)
        assert peak<.0005 and max(jumps)<.015
        print('Learned',enable,'median ms',round(median(timings),4),'peak pin error',peak,'peak COG step',max(jumps))
    assert ad.action==original
    print('PASS learned drag, geometry fallback, pinned tips and saved comparisons')
    addon.unregister()
