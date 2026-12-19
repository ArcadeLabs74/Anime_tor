"""Build local normalized examples from selected verified actions only."""
import sys,bpy,numpy as np
from pathlib import Path
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
from motion_tools.between import PRIMARY
from motion_tools.arc import basis
assert bpy.app.background
c=bpy.context
rig=c.object
p=rig.pose.bones
leg=sum(p[n].length for n in ('thigh_l','calf_l'))
arm=sum(p[n].length for n in ('upperarm_l','lowerarm_l'))
examples=[]
reaches=[]
for a in bpy.data.actions:
    code=a.get('cmu_id')
    if code not in ('02_01','02_03','02_04','15_06','16_08','136_09') or a.get('review_frames'):
        continue
    rig.animation_data.action=a
    data=[]
    for f in range(1,int(a.frame_range[1])+1):
        c.scene.frame_set(f)
        data.append([tuple(p[n].head) for n in (*PRIMARY,'upperarm_l','upperarm_r')])
    data=np.asarray(data)
    for n in [6,10,16,22]:
        t=np.linspace(0,1,n+1)
        inv=np.linalg.pinv(np.stack(basis(t),axis=1))
        for i in range(0,len(data)-n,3):
            segment=data[i:i+n+1]
            start,end=segment[0],segment[-1]
            x=segment[:,:5]/leg
            delta=x[-1]-x[0]
            if np.linalg.norm(delta)<.045:
                continue
            coeff=np.einsum('it,tjk->jik',inv,x-x[0]-t[:,None,None]*delta)
            examples.append((x[0]-x[0,0],delta,n/30,coeff))
            if code=='15_06':
                for side in (0,1):
                    hand=1+side
                    d=(end[hand]-start[hand])/arm
                    if .035<np.linalg.norm(d)<.8:
                        reaches.append(np.r_[side,(start[hand]-start[5+side])/arm,d,(end[0]-start[0])/arm])
pose,delta,seconds,coeff=map(lambda a:np.asarray(a,dtype='f'),zip(*examples))
print('Examples',len(pose),len(reaches))
np.savez_compressed(root/'motion_tools'/'examples.npz',pose=pose,delta=delta,seconds=seconds,coeff=coeff,reaches=np.asarray(reaches,dtype='f'))
