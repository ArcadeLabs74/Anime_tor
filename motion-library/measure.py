"""Hold out the walk-stop and turn. Compare raw arc models without IK or lift."""
import sys,bpy,numpy as np,json
from pathlib import Path
base=Path(__file__).resolve().parent
sys.path.insert(0,str(base.parent))
from motion_tools import between as bt,recorded,arc,joints
c=bpy.context
r=c.object
leg=sum(r.pose.bones[n].length for n in ('thigh_l','calf_l'))
out={}
for action in bpy.data.actions:
    k=action.get('cmu_id')
    if not k: continue
    r.animation_data.action=action
    positions=[]
    old=new=None
    defects=[0,0]
    for f in range(1,int(action.frame_range[1])+1):
        c.scene.frame_set(f)
        ev=r.evaluated_get(c.evaluated_depsgraph_get())
        positions.append([list(ev.pose.bones[n].head) for n in bt.PRIMARY])
        try: old=joints.check(ev,old,wrists=True)
        except ValueError: defects[0]+=1; old=None
        try: new=joints.check(ev,new,wrists=True,follow_heading=True)
        except ValueError: defects[1]+=1; new=None
    row=out[k]={'root_warnings':defects[0],'heading_warnings':defects[1]}
    if k not in ('16_17','16_33'):continue
    xyz=np.array(positions)/leg
    errors=[]
    for n in (6,10,16,22):
        for start in range(0,len(xyz)-n,4):
            x=xyz[start:start+n+1]
            t=np.linspace(0,1,n+1)
            linear=x[0]+t[:,None,None]*(x[-1]-x[0])
            def err(y):
                return np.linalg.norm(y[1:-1]-x[1:-1],axis=-1).mean()*leg
            values=[err(linear)]
            for method in (arc.predict,recorded.curve):
                try: params=method(x[0],x[-1],n/30)
                except ValueError: break
                values.append(err(linear+np.einsum('it,jik->tjk',np.stack(arc.basis(t)),params)))
            if len(values)==3:errors.append(values)
    row['matched_windows']=len(errors)
    row['mean_BU_linear_learned_recorded']=np.mean(errors,axis=0).tolist()
print(out)
(base/'comparison.json').write_text(json.dumps(out,indent=2)+'\n')
