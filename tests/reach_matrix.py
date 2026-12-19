"""Exercise a modest translation at the start, middle and end of each action."""
import sys,bpy
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import motion_tools
from motion_tools.posing import Solve,LIMBS
motion_tools.register()
c=bpy.context
rig=c.object
for name in ['Vault','Ledge_Climb','Ledge_Hang','Ledge_Grab','Mantle']:
    rig.animation_data.action=bpy.data.actions[name]
    end=int(rig.animation_data.action.frame_range[1])
    for f in [1,end//2,end]:
        c.scene.frame_set(f)
        for target in LIMBS:
            assert bpy.ops.motion_tools.select_control(target=target)=={'FINISHED'}
            p=Solve(c)
            p.preview(c,(.025,-.03,.04),.35,.65)
            p.restore(c)
    print('PASS',name,12,'previews')
motion_tools.unregister()
