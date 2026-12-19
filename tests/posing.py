from pathlib import Path
import bpy,sys
from mathutils import Vector as V
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
import motion_tools
from motion_tools.posing import Solve,LIMBS,COG
motion_tools.register()
ctx=bpy.context
rig=ctx.object
scene=ctx.scene
pb=rig.pose.bones
ad=rig.animation_data
action=ad.action
slot=ad.action_slot
scene.frame_set(6)
def select(n):
    assert bpy.ops.motion_tools.select_control(target=n)=={'FINISHED'}
def sample():
    return {n:pb[l].tail.copy() for n,(_,l) in LIMBS.items()}
def trial(target,delta):
    select(target)
    tips=sample()
    before=pb[COG].head.copy()
    solve=Solve(ctx)
    travel=solve.preview(ctx,delta,.35,.65)
    print(target,'body travel',travel,flush=True)
    assert travel>.001
    solve.restore(ctx)
    assert (pb[COG].head-before).length<1e-5 and ad.action==action
    assert bpy.ops.motion_tools.auto_pose(delta=delta)=={'FINISHED'}
    assert ad.action!=action
    scene.frame_set(5)
    scene.frame_set(6)
    for n,pos in sample().items():
        difference=pos-tips[n]
        expected=V(delta) if n==target else V()
        assert (difference-expected).length<.0005,(n,difference,expected)
    edited=ad.action
    ad.action=action
    ad.action_slot=slot
    scene.frame_set(6)
    bpy.data.actions.remove(edited)
    assert all((v-tips[k]).length<1e-5 for k,v in sample().items())
for name,delta in [('CTRL_arm_ik_l',(.08,-.05,.12)),('CTRL_arm_ik_r',(.08,0,.04)),
                   ('CTRL_leg_ik_l',(.04,0,.06)),('CTRL_leg_ik_r',(0,-.05,.05)),(COG,(.02,0,-.03))]:
    trial(name,delta)
print('PASS both hands, feet, COG, cancellation, pins, persistence')
select('CTRL_arm_ik_l')
try:
    Solve(ctx).preview(ctx,(4,0,0),.35,.65)
except ValueError:
    pass
else:
    raise AssertionError('accepted unreachable goal')
assert ad.action==action
print('PASS reach rejection')
motion_tools.unregister()
