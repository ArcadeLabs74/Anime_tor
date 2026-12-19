"""Deterministic hand-drag benchmark for the optional provider boundary."""
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import sys,bpy
from mathutils import Vector as V
root=Path(__file__).resolve().parents[1]


class Fixture:
    def __init__(self,output):
        self.output=output

    def predict(self,features):
        assert len(features)==34
        if self.output is None:
            raise RuntimeError('Unavailable')
        return self.output


with TemporaryDirectory() as temp:
    with ZipFile(root/'motion_tools-0.19.0.zip') as z:
        z.extractall(Path(temp)/'motion_tools')
    sys.path.insert(0,temp)
    import motion_tools as addon
    from motion_tools.posing import Solve,COG,LIMBS
    addon.register()
    ctx=bpy.context
    rig=ctx.object
    ad=rig.animation_data
    pb=rig.pose.bones
    for label,action,frame,dz,side in [
            ('reach','Lean | Draft',1,0,'l'),
            ('crouch','Lean | Draft',1,-.12,'l'),
            ('off balance','Lean | Draft',15,0,'r'),
            ('step','Walk | Grounded',24,0,'r'),
            ('asymmetric','Walk | Grounded',40,0,'l')]:
        ad.action=bpy.data.actions[action]
        ctx.scene.frame_set(frame)
        if dz:
            bone=pb[COG]
            m=bone.matrix.copy()
            m.translation.z+=dz
            bone.matrix=m
            ctx.view_layer.update()
        name='CTRL_arm_ik_'+side
        assert bpy.ops.motion_tools.select_control(target=name)=={'FINISHED'}
        delta=V((.025,-.03,.04))
        for mode,provider in [('geometric',None),('suggested',Fixture((0,-.02,.01))),
                              ('fallback',Fixture((float('nan'),0,0))),('fallback',Fixture((2,0,0))),
                              ('fallback',Fixture(())),('fallback',Fixture(None))]:
            solver=Solve(ctx,provider)
            shift=solver.preview(ctx,delta,.35,.65)
            err=max((pb[l].tail-solver.tips[key]-(delta if key==name else V())).length
                    for key,(_,l) in LIMBS.items())
            assert solver.proposal_status.startswith(mode),solver.proposal_status
            assert err<.0005
            if mode=='geometric':
                baseline=shift
            elif mode=='fallback':
                assert abs(shift-baseline)<1e-6
            if mode!='fallback':
                print(label,mode,'COG',round(shift,6),'peak error',round(err,7))
            solver.restore(ctx)
    print('PASS five poses, normalized inputs, bounded suggestions and four fallbacks')
    addon.unregister()
