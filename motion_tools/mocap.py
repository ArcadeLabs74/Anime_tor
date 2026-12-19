"""Transfer pelvis, torso and four endpoint trajectories to the Zero Point rig."""
from pathlib import Path
from math import atan2,ceil,floor
import re
import bpy
from mathutils import Vector as V, Quaternion
from .posing import COG,SPINE,LIMBS,limited
from .proposals import ORDER


def mapping(source):
    names={}
    for bone in source.pose.bones:
        raw=bone.name.rsplit(':',1)[-1].lower()
        key=re.sub('[^a-z0-9]','',raw).removeprefix('mixamorig')
        names.setdefault(key,[]).append(bone.name)
    def pick(*aliases):
        for name in aliases:
            found=names.get(name,[])
            if len(found)==1:
                return found[0]
            if found:
                raise ValueError('Ambiguous source joint '+name)
        raise ValueError('Missing source joint '+aliases[0])
    result={'hips':pick('hips','pelvis','hip')}
    for key in ORDER:
        side=key[-1]
        word='left' if side=='l' else 'right'
        if 'arm' in key:
            trio=(pick(word+'arm',word+'upperarm','upperarm'+side,side+'humerus'),
                  pick(word+'forearm',word+'lowerarm','lowerarm'+side,side+'radius'),
                  pick(word+'hand','hand'+side,side+'wrist'))
        else:
            trio=(pick(word+'upleg',word+'thigh','thigh'+side,side+'femur'),
                  pick(word+'leg',word+'calf','calf'+side,side+'tibia'),
                  pick(word+'foot','foot'+side,side+'foot'))
        result[key]=trio
    return result


def import_file(path):
    """Import in a disposable background file, returning the animated skeleton."""
    path=Path(path).resolve(strict=True)
    before={obj.session_uid for obj in bpy.data.objects}
    if path.suffix.lower()=='.bvh':
        bpy.ops.import_anim.bvh(filepath=str(path),axis_forward='-Z',axis_up='Y',
                                use_fps_scale=True,update_scene_duration=False)
    elif path.suffix.lower()=='.fbx':
        bpy.ops.import_scene.fbx(filepath=str(path),use_anim=True,use_image_search=False)
    else:
        raise ValueError('Expected BVH or FBX')
    found=[o for o in bpy.data.objects if o.session_uid not in before and o.type=='ARMATURE'
           and o.animation_data and o.animation_data.action]
    if len(found)!=1:
        raise ValueError('Expected exactly one animated skeleton')
    return found[0]


def capture(ctx,source,limit=5000):
    bones=mapping(source)
    if not source.animation_data or not source.animation_data.action:
        raise ValueError('Select an animated source')
    first,last=source.animation_data.action.frame_range
    start,end=ceil(first),floor(last+.001)
    if end<=start or end-start+1>limit:
        raise ValueError(f'Use a clip of 2 to {limit} frames')
    poses=[]
    for frame in range(start,end+1):
        ctx.scene.frame_set(frame)
        ev=source.evaluated_get(ctx.evaluated_depsgraph_get())
        def joint(k):
            return ev.matrix_world@ev.pose.bones[k].head
        chains=[[joint(n) for n in bones[key]] for key in ORDER]
        if any((a-b).length<1e-6 or (b-c).length<1e-6 for a,b,c in chains):
            raise ValueError('Degenerate joint chain')
        poses.append((joint(bones['hips']),chains))
    return poses


def retarget(ctx,rig,source,label,*,poses=None):
    """Use one frozen Zero Point template and write only a new action."""
    if rig==source:
        raise ValueError('Use a separate source rig')
    scene=ctx.scene
    frame,sub=scene.frame_current,scene.frame_subframe
    ad=rig.animation_data
    if not ad or not ad.action or not ad.action_slot or ad.use_tweak_mode or any(not x.mute for x in ad.nla_tracks):
        raise ValueError('Choose a local Zero Point template action without active NLA')
    original,slot=ad.action,ad.action_slot
    if len(original.layers)!=1 or len(original.layers[0].strips)!=1:
        raise ValueError('Use a single layer and strip')
    trial=None
    accepted=False
    try:
        if poses is None:
            poses=capture(ctx,source)
        scene.frame_set(frame)
        pb=rig.pose.bones
        trial=original.copy()
        trial.name='Transfer | '+label
        trial.use_fake_user=False
        ad.action=trial
        ad.action_slot=next(s for s in trial.slots if s.identifier==slot.identifier)
        bag=trial.layers[0].strips[0].channelbag(ad.action_slot)
        for fc in bag.fcurves:
            if fc.modifiers or fc.sampled_points or fc.lock:
                raise ValueError('Use an editable template without curve modifiers')
            value=fc.evaluate(frame)
            fc.keyframe_points.clear()
            fc.keyframe_points.insert(1,value)
            fc.update()
        scene.frame_set(1)
        base=pb[COG].head.copy()
        rest=pb[SPINE].rotation_quaternion.copy()
        axes=pb[SPINE].matrix.to_quaternion()
        pelvis,chains=poses[0]
        lateral=chains[2][0]-chains[3][0]
        orient=Quaternion((0,0,1),-atan2(lateral.y,lateral.x))
        lengths=[[pb[b].length for b in LIMBS[key]] for key in ORDER]
        scale=sum(lengths[2])/sum((a-b).length for a,b in zip(chains[2],chains[2][1:]))
        floor_z=min(chain[2].z for _,pose in poses for chain in pose[2:])
        def place(key,point,i):
            bone=pb[key]
            mat=bone.matrix.copy()
            mat.translation=point
            bone.location=rig.convert_space(pose_bone=bone,matrix=mat,from_space='POSE',to_space='LOCAL').translation
            if not bone.keyframe_insert(data_path='location',frame=i,group=key):
                raise ValueError('Cannot key '+key)
        # Keep evaluation on one frame while computing control transforms.
        for i,(hips,chains) in enumerate(poses,1):
            center=base+orient@((hips-pelvis)*scale)
            torso=(chains[0][0]+chains[1][0])*.5-hips
            tilt=V((0,0,1)).rotation_difference((orient@torso).normalized())
            if tilt.angle>.95:
                tilt=Quaternion().slerp(tilt,.95/tilt.angle)
            place(COG,center,i)
            pb[SPINE].rotation_quaternion=rest@axes.inverted()@tilt@axes
            pb[SPINE].keyframe_insert(data_path='rotation_quaternion',frame=i,group=SPINE)
            ctx.view_layer.update()
            for k,key in enumerate(ORDER):
                a,b,c=chains[k]
                u,v=lengths[k]
                delta=orient@((b-a).normalized()*u+(c-b).normalized()*v)
                joint=pb[LIMBS[key][0]].head
                goal=joint+limited(delta,(u+v)*.995)
                if k>=2:
                    goal.z=.105+(c.z-floor_z)*scale
                    goal=joint+limited(goal-joint,(u+v)*.995)
                place(key,goal,i)
        trial.update_tag()
        rig.update_tag()
        original.use_fake_user=True
        accepted=True
        return len(poses)
    finally:
        if trial and not accepted:
            ad.action=original
            ad.action_slot=slot
            bpy.data.actions.remove(trial)
        scene.frame_set(frame,subframe=sub)
