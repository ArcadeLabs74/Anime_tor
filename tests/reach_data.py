"""Run in Blender on Zero-Point-Terrain.blend. Export only normalized pose pairs."""
from pathlib import Path
import bpy,sys,numpy as np
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
from motion_tools.proposals import Reach,ORDER
from motion_tools.posing import COG,SPINE,LIMBS
ctx=bpy.context
rig=ctx.object
pb=rig.pose.bones
output={}
for name in ('Ledge_Grab','Ledge_Climb','Ledge_Hang','Mantle','Vault'):
    action=bpy.data.actions[name]
    rig.animation_data.action=action
    frames=[]
    for f in range(1,int(action.frame_range[1])+1):
        ctx.scene.frame_set(f)
        pivot=pb[SPINE].head.copy()
        joints=[pb[LIMBS[k][0]].head-pivot for k in ORDER]
        goals=[pb[LIMBS[k][1]].tail.copy() for k in ORDER]
        lengths=[sum(pb[n].length for n in LIMBS[k]) for k in ORDER]
        frames.append((pivot,joints,goals,lengths,pb[COG].head.copy()))
    rows=[]
    for i,(pivot,joints,goals,lengths,body) in enumerate(frames):
        for j,(_,_,future,_,end) in enumerate(frames):
            if not 1<=abs(i-j)<=8:
                continue
            for side in (0,1):
                delta=future[side]-goals[side]
                if not .005<delta.length<.32 or (end-body).length>.24:
                    continue
                request=Reach(side,delta,joints,[g-pivot for g in goals],lengths,.35,.65)
                rows.append((*request.features(),*((end-body)/lengths[side])))
    output[name]=np.asarray(rows,dtype='f').reshape(-1,37)
    print(name,len(rows),flush=True)
np.savez(sys.argv[-1],**output)
