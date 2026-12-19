"""Compare sampled Zero Point actions to hash-pinned CMU BVHs in isolated Blender."""
import argparse, hashlib, json, sys
from pathlib import Path
import bpy
import numpy as np

root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
from motion_tools import mocap

clips={
    'walk':('02_01','cf56db43157acc3d200b3d4215523f54d354a8926bea67e1f6c8031bd335ba7e'),
    'run':('02_03','6f4d38b92b041221030de2e1058903e0f7a8fa08f9c6c9efabf7df9a128011ac'),
    'jump':('13_10','0cae88c2ae622232040f4ea7a8251ea9b2c02f4c9e0d88610f6f5e05368a838d')}
parser=argparse.ArgumentParser()
parser.add_argument('directory',type=Path)
parser.add_argument('--extra',nargs=3,action='append',metavar=('MOTION','BLEND','ACTION'))
parser.add_argument('--output',type=Path,default=root/'evidence/motion-reference.json')
args=parser.parse_args(sys.argv[sys.argv.index('--')+1:])
assert bpy.app.background
ctx=bpy.context

def sample(rig,first,last,source):
    chains=mocap.mapping(rig)
    toes=['LeftToeBase','RightToeBase'] if source else ['ball_l','ball_r']
    rows=[]
    for frame in range(first,last+1):
        ctx.scene.frame_set(frame)
        ev=rig.evaluated_get(ctx.evaluated_depsgraph_get())
        def pos(name):
            return np.array(ev.matrix_world@ev.pose.bones[name].head)
        rows.append([[*(pos(j) for j in chains[f'CTRL_{kind}_ik_{side}']),pos(toes[i])]
                     for kind in ['arm','leg'] for i,side in enumerate('lr')])
    return np.array(rows)

def length(v):
    return np.linalg.norm(v,axis=-1)

def summarize(data,first,jump):
    thigh,calf,ankle,toe=data.transpose(2,0,1,3)
    u,v=calf-thigh,ankle-calf
    bend=np.degrees(np.arccos(np.clip((u*v).sum(-1)/(length(u)*length(v)),-1,1)))
    leg=np.median((length(u)+length(v))[:,2:])
    foot=(toe-ankle)[:,2:]
    pitch=np.degrees(np.arctan2(foot[:,:,2],length(foot[:,:,:2])))
    info={}
    start,end=0,len(data)
    if jump:
        # Find the highest simultaneous clearance of ankle and toe on both sides.
        heights=data[:,2:,2:,2]/leg
        clearance=np.min(heights-np.percentile(heights,5,axis=0),axis=(1,2))
        apex=int(clearance.argmax())
        if clearance[apex]<.07:
            raise ValueError('No clear jump')
        land=next(i for i in range(apex+1,len(data)) if clearance[i]<.04)
        start,end=max(0,apex-20),min(len(data),land+13)
        info.update(peak_clearance_frame=apex+first,estimated_landing=land+first,
                    landing_peak_knee_deg=round(float(bend[land:end,2:].max()),2))
    def stats(values):
        return np.percentile(values[start:end],[5,50,95]).round(2).tolist()
    info.update(frames=[start+first,end+first-1],knee_deg=stats(bend[:,2:]),
                elbow_deg=stats(bend[:,:2]),foot_pitch_deg=stats(pitch))
    return info

report={'fps':30,'blender':bpy.app.version_string,'reference':{},'actions':[]}
for motion,(name,sha) in clips.items():
    file=args.directory/f'ref{name}.bvh'
    assert hashlib.sha256(file.read_bytes()).hexdigest()==sha
    bpy.ops.wm.read_factory_settings(use_empty=True)
    ctx.scene.render.fps=30
    rig=mocap.import_file(file)
    first,last=rig.animation_data.action.frame_range
    first=int(np.ceil(first))+3
    result=summarize(sample(rig,first,int(last),True),first,motion=='jump')
    result.update(sha256=sha,clip=name,url=f'https://raw.githubusercontent.com/una-dinosauria/cmu-mocap/master/data/{int(name[:2]):03}/{name}.bvh')
    report['reference'][motion]=result
    print(motion,result,flush=True)

cases=[('walk','Zero-Point-Locomotion.blend','Walk | Grounded'),
       ('walk','Zero-Point-Locomotion.blend','Walk | Locomotion'),
       ('run','Zero-Point-Run.blend','Run | Draft'),
       ('run','Zero-Point-Run.blend','Run | Corrected'),
       ('jump','Zero-Point-Jump.blend','Jump | Gravity corrected')]
for motion,filename,action in cases+(args.extra or []):
    file=root/filename
    bpy.ops.wm.open_mainfile(filepath=str(file),use_scripts=False)
    scene=ctx.scene
    assert scene.render.fps/scene.render.fps_base==30
    rig=ctx.object
    rig.animation_data.action=bpy.data.actions[action]
    if rig.animation_data.action.get('cmu_id'):
        scene.frame_start,scene.frame_end=map(int,rig.animation_data.action.frame_range)
    result=summarize(sample(rig,scene.frame_start,scene.frame_end,False),scene.frame_start,motion=='jump')
    reference=report['reference'][motion]
    result.update(motion=motion,file=file.name,action=action)
    result['quantile_mae_deg']={key:round(float(np.abs(np.subtract(result[key],reference[key])).mean()),2)
                                for key in ('elbow_deg','knee_deg','foot_pitch_deg')}
    report['actions'].append(result)
    print(result,flush=True)
args.output.write_text(json.dumps(report,indent=2)+'\n')
print('PASS reference comparison')
