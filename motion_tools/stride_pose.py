"""Rebuild walking posture on Zero Point while retaining foot controls."""
from math import sqrt
from mathutils import Vector as V
from .posing import COG,LIMBS
from .lock import validate,location_curves,bake

UP=V((0,0,1))


def rebuild(ctx,rig,forward,period,running):
    cfg=ctx.scene.mt_physics
    ad=rig.animation_data
    frames=range(cfg.start,cfg.end+1)
    arms=['CTRL_arm_ik_'+side for side in 'lr']
    poles=[key.replace('_ik_','_pole_') for key in LIMBS]
    values={name:{} for name in [COG,*arms,*poles]}
    channels={}
    for name in values:
        bone=rig.pose.bones[name]
        _,path,curves=validate(rig,bone,cfg.start,cfg.end,inactive_hand=name in arms)
        if len(curves)!=3 or not bone.parent or bone.parent.name!='root':
            raise ValueError('Use keyed Zero Point root controls on '+name)
        channels[name]=(path,curves)
    for name in arms:
        bone=rig.pose.bones[name]
        path=bone.path_from_id('rotation_quaternion')
        curves=location_curves(ad.action,ad.action_slot,path)
        if (bone.rotation_mode!='QUATERNION' or any(bone.lock_rotation) or bone.lock_rotation_w
            or len(curves)!=4 or any(fc.data_path==path for fc in ad.drivers)
            or any(fc.lock or fc.mute or fc.modifiers or fc.sampled_points or not fc.keyframe_points
                   or fc.extrapolation!='CONSTANT' or any(not k.co.x.is_integer() for k in fc.keyframe_points)
                   for fc in curves.values())):
            raise ValueError('Use editable wrist quaternion keys')
        channels[name+' rot']=(path,curves)
        values[name+' rot']={}

    def write(name):
        path,curves=channels[name]
        samples=values[name]
        lo=min(cfg.start,min(int(fc.range()[0]) for fc in curves.values()))
        hi=max(cfg.end,max(int(fc.range()[1]) for fc in curves.values()))
        if hi-lo>20000:
            raise ValueError('Control keys span over 20,000 frames')
        # Freeze the outside samples before replacing the trial's curves.
        for f in range(lo,hi+1):
            if f not in samples:
                samples[f]=tuple(curves[k].evaluate(f) for k in range(len(curves)))
        bake(rig,path,curves,samples,dimensions=len(curves))

    lateral=V((-forward.y,forward.x,0))
    targets=[]
    for f in frames:
        ctx.scene.frame_set(f)
        ev=rig.evaluated_get(ctx.evaluated_depsgraph_get())
        pb=ev.pose.bones
        world=ev.matrix_world
        if any(not con.mute and con.influence>.0001 for name in arms for con in pb[name].constraints):
            raise ValueError('Disable weapon follow before rebuilding arm swing')
        feet=[world@pb['CTRL_leg_ik_'+side].head for side in 'lr']
        cog=world@pb[COG].head
        mid=sum(feet,V())*.5
        targets.append((feet,cog,mid))
    radius=max(2,min(12,round(period*.42)))
    heights=[]
    positions=[]
    for i,f in enumerate(frames):
        ctx.scene.frame_set(f)
        ev=rig.evaluated_get(ctx.evaluated_depsgraph_get())
        pb=ev.pose.bones
        world=ev.matrix_world
        feet,cog,mid=targets[i]
        avg=sum((targets[max(0,min(len(frames)-1,i+j))][2] for j in range(-radius,radius+1)),V())/(2*radius+1)
        p=cog+forward*((avg-cog).dot(forward)+.028)
        p+=lateral*((mid-p).dot(lateral)*.45)
        ceilings=[]
        for side,foot in zip('lr',feet):
            thigh,calf=pb['thigh_'+side],pb['calf_'+side]
            hip=world@thigh.head-cog
            length=sum((world.to_3x3()@b.vector).length for b in (thigh,calf))
            square=(length*.981)**2-(foot-p-hip).xy.length_squared
            if square<=0:
                raise ValueError(f'Step exceeds leg reach at {f}')
            ceilings.append(foot.z-hip.z+sqrt(square))
        heights.append(min(ceilings))
        positions.append(p)
    goals=[]
    for i,f in enumerate(frames):
        ctx.scene.frame_set(f)
        ev=rig.evaluated_get(ctx.evaluated_depsgraph_get())
        pb=ev.pose.bones
        world=ev.matrix_world
        feet,cog,mid=targets[i]
        p=positions[i]
        p.z=min(heights[i],sum(heights[max(0,min(len(frames)-1,i+j))] for j in range(-3,4))/7)
        def place(name,goal):
            mat=world@pb[name].matrix
            mat.translation=goal
            values[name][f]=ev.convert_space(pose_bone=pb[name],matrix=mat,from_space='WORLD',to_space='LOCAL').translation.copy()
        place(COG,p)
        wrists={}
        for side,sign,foot in zip('lr',(1,-1),feet):
            upper=pb['upperarm_'+side]
            shoulder=world@upper.head+p-cog
            lead=max(-1,min(1,(feet[0]-feet[1]).dot(forward)/.4))*sign
            swing=.055-.21*lead
            if running:
                swing=.18-.22*lead
            length=sum((world.to_3x3()@pb[part+side].vector).length for part in ('upperarm_','lowerarm_'))
            reach=length*(.81 if running else .95)
            down=sqrt(max(.025,reach**2-swing**2-.055**2))
            wrist=shoulder+sign*lateral*.055+forward*swing-UP*down
            name='CTRL_arm_ik_'+side
            place(name,wrist)
            wrists[name]=wrist
            place('CTRL_arm_pole_'+side,shoulder-forward*.55+sign*lateral*.095-UP*.3)
            place('CTRL_leg_pole_'+side,p+forward*.68+sign*lateral*.13-UP*.4)
        goals.append(wrists)
    for name in [COG,*arms,*poles]:
        write(name)
    for i,f in enumerate(frames):
        ctx.scene.frame_set(f)
        ev=rig.evaluated_get(ctx.evaluated_depsgraph_get())
        pb=ev.pose.bones
        for side,sign in zip('lr',(1,-1)):
            name='CTRL_arm_ik_'+side
            # Reject a flipped bend even when ankle and sole positions are exact.
            thigh=pb['thigh_'+side]
            calf=pb['calf_'+side]
            axis=(calf.tail-thigh.head).normalized()
            bend=thigh.vector-axis*thigh.vector.dot(axis)
            if (ev.matrix_world.to_3x3()@bend).dot(forward)<=0:
                raise ValueError(f'Knee points backward at frame {f}. Check pole targets')
            wrist=pb[name]
            direction=(ev.matrix_world.to_3x3()@pb['lowerarm_'+side].vector).normalized()
            mat=ev.matrix_world@wrist.matrix
            rest=(ev.matrix_world.to_3x3()@wrist.bone.vector).normalized()
            rot=rest.rotation_difference(direction)@ev.matrix_world.to_quaternion()@wrist.bone.matrix_local.to_quaternion()
            target=rot.to_matrix().to_4x4()
            target.translation=mat.translation
            q=ev.convert_space(pose_bone=wrist,matrix=target,from_space='WORLD',to_space='LOCAL').to_quaternion()
            if i:
                q.make_compatible(values[name+' rot'][f-1])
            values[name+' rot'][f]=q
    for name in arms:
        write(name+' rot')
    return goals
