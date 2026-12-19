"""Contact-relative polish for upright, forward-moving Zero Point actions."""
from math import cos, sin, radians, pi, sqrt
import bpy
from bpy.props import BoolProperty, FloatProperty, PointerProperty
from mathutils import Vector as V, Quaternion, Matrix
from . import physics as ph, joints, rhythm
from .advanced import runs
from .terrain import Ground, UP
from .lock import validate,location_curves,bake
from .ghost import rig_for
from .posing import COG, LIMBS

def ground_at(ctx,ev,settings):
    if not settings.terrain:
        return None
    opt=ctx.scene.mt_terrain
    if not opt.mesh or opt.mesh.find_armature()==ev.original:
        raise ValueError('Select an independent terrain mesh')
    return Ground(opt.mesh.evaluated_get(ctx.evaluated_depsgraph_get()),opt.distance)


def gap(p,ground,cfg):
    return p.z-(ground.hit(p)[0] if ground else cfg.floor)


def roll_schedule(flags,fps,jump):
    result=[0.]*len(flags)
    for a,b in runs(flags):
        duration=b-a+1
        n=max(1,min(round(.16*fps),duration//2))
        for i in range(a,b+1):
            if a:
                result[i]+= (9 if jump else -9)*max(0,1-(i-a)/n)**2
            if b<len(flags)-1:
                result[i]+= (13 if jump else 19)*max(0,1-(b-i)/n)**2
    for a,b in runs([not value for value in flags]):
        if not a or b==len(flags)-1:
            continue
        for i in range(a,b+1):
            t=(i-a+1)/(b-a+2)
            blend=t*t*(3-2*t)
            result[i]=(1-blend)*result[a-1]+blend*result[b+1]
    return result


def source_channels(rig,keys,cfg):
    channels={}
    ad=rig.animation_data
    for name,prop in keys:
        b=rig.pose.bones[name]
        if prop=='location':
            _,path,curves=validate(rig,b,cfg.start,cfg.end,inactive_hand=name.startswith('CTRL_arm_ik_'))
        else:
            path=b.path_from_id(prop)
            if b.rotation_mode!='QUATERNION' or any(b.lock_rotation) or b.lock_rotation_w:
                raise ValueError('Unlock quaternion rotation for '+name)
            curves=location_curves(ad.action,ad.action_slot,path)
        if (len(curves)!=(3 if prop=='location' else 4) or any(fc.data_path==path for fc in ad.drivers)
            or any(fc.lock or fc.modifiers or fc.mute or fc.sampled_points or not fc.keyframe_points
                   or fc.extrapolation!='CONSTANT' or any(not k.co.x.is_integer() for k in fc.keyframe_points)
                   or max(cfg.end,fc.range()[1])-min(cfg.start,fc.range()[0])>20000 for fc in curves.values())):
            raise ValueError('Use fully keyed, editable whole-frame channels on '+name)
        channels[name,prop]=(path,curves)
    return channels


def local(ev,bone,mat):
    return ev.convert_space(pose_bone=bone,matrix=mat,from_space='WORLD',to_space='LOCAL')


def polish(ctx,rig):
    s=ctx.scene
    cfg=s.mt_physics
    opt=rig.mt_natural
    if rig.mt_advanced.trial or rig.mt_between.trial:
        raise ValueError('Finish the active preview first')
    if not 3<=cfg.end-cfg.start<=600:
        raise ValueError('Use 4–601 frames')
    frames=range(cfg.start,cfg.end+1)
    loc,rot='location','rotation_quaternion'
    keys=[(COG,loc)]+[(name,prop) for name in LIMBS for prop in (loc,rot)]
    if opt.coordinated:
        keys+=rhythm.channels()
    channels=source_channels(rig,keys,cfg)
    ad=rig.animation_data
    source,slot=ad.action,ad.action_slot
    time,sub=s.frame_current,s.frame_subframe
    trial=None
    done=False
    def evaluate(f):
        s.frame_set(f)
        return rig.evaluated_get(ctx.evaluated_depsgraph_get())
    try:
        soles=[]
        centers=[]
        strides=[]
        flags={side:[] for side in 'lr'}
        for f in frames:
            ev=evaluate(f)
            ground=ground_at(ctx,ev,opt)
            sites=list(ph.soles(ev,cfg))
            soles.append({side:[p for k,p in sites if k==side] for side in 'lr'})
            root=ev.pose.bones['root']
            front=(ev.matrix_world@root.matrix@root.bone.matrix_local.inverted()).to_quaternion()@V((0,-1,0))
            strides.append((ev.matrix_world.to_3x3()@(ev.pose.bones['foot_r'].head-ev.pose.bones['foot_l'].head)).dot(front))
            centers.append(ev.matrix_world@ev.pose.bones[COG].head)
            for side in 'lr':
                flags[side].append(min(gap(p,ground,cfg) for p in soles[-1][side])<=cfg.tolerance)
        air=[not l and not r for l,r in zip(*flags.values())]
        fps=s.render.fps/s.render.fps_base
        jump=any(b-a+1>=fps*.25 for a,b in runs(air))
        running=any(air) and not jump
        angles={side:roll_schedule(flags[side],fps,jump) for side in 'lr'}
        swing={side:[0.]*len(frames) for side in 'lr'}
        for side in 'lr':
            for a,b in runs([not flag for flag in flags[side]]):
                if a and b<len(frames)-1:
                    for j in range(a,b+1):
                        t=(j-a+1)/(b-a+2)
                        swing[side][j]=sin(pi*t)**2*(1+.42*cos(pi*t))
                        if running:
                            angles[side][j]+=28*swing[side][j]
                        elif not jump:
                            angles[side][j]*=1-.85*sin(pi*t)
        if opt.coordinated:
            phases=rhythm.signal(flags,[x/(.30 if running else .37) for x in strides],fps,jump)
        trial=source.copy()
        trial.use_fake_user=False
        ad.action=trial
        ad.action_slot=next(t for t in trial.slots if t.identifier==slot.identifier)
        for gain in (1.,.65,.35):
            values={key:{} for key in keys}
            goals=[]
            ad.action=source
            ad.action_slot=slot
            for i,f in enumerate(frames):
                ev=evaluate(f)
                world=ev.matrix_world
                pb=ev.pose.bones
                ground=ground_at(ctx,ev,opt)
                basis=(world@pb['root'].matrix@pb['root'].bone.matrix_local.inverted()).to_quaternion()
                axis=basis@V((1,0,0))
                forward=basis@V((0,-1,0))
                cog=pb[COG]
                mat=world@cog.matrix
                shift=V()
                if not jump:
                    width=min(5,len(frames)//3)
                    fade=min(i/width,(len(frames)-1-i)/width,1)
                    mean=sum((centers[min(len(frames)-1,max(0,i+j))] for j in range(-width,width+1)),V())/(2*width+1)
                    shift=forward*(mean-centers[i]).dot(forward)*opt.ease*fade
                    load=sum((int(flags['l'][j])-int(flags['r'][j])) for j in range(max(0,i-3),min(i+4,len(frames))))/7
                    shift+=axis*(.012*load*opt.transfer*fade)
                    shift*=gain
                if opt.coordinated:
                    phase=phases[i]
                    rhythm.torso(pb,values,f,phase,jump,running,gain*opt.torso)
                    rhythm.fingers(pb,values,f,running,gain*opt.relax)
                    support,_,compression=phase[:3]
                    if jump:
                        shift-=UP*(.026*compression*opt.transfer*gain)
                    else:
                        shift-=UP*((.045 if running else .0)*abs(support)*opt.transfer*gain)
                mat.translation+=shift
                values[COG,loc][f]=local(ev,cog,mat).translation.copy()
                targets={}
                for side in 'lr':
                    key='CTRL_leg_ik_'+side
                    bone=pb[key]
                    foot=world@bone.matrix
                    points=soles[i][side]
                    angle=angles[side][i]*opt.roll*gain
                    if not running and not jump:
                        angle*=.65
                    if opt.coordinated:
                        # A forefoot landing for jumps, a heel strike for forward steps.
                        angle*=1.85 if jump else (1.18 if running else 1.55)
                        if jump:
                            angle+=16*swing[side][i]*gain*opt.roll
                    q=Quaternion(axis,radians(angle))
                    pivot=sum(points[-2:] if angle>=0 else points[:2],V())*.5
                    moved=[pivot+q@(p-pivot) for p in points]
                    dz=min(gap(p,ground,cfg) for p in points)-min(gap(p,ground,cfg) for p in moved)
                    dest=q.to_matrix().to_4x4()@foot
                    dest.translation=pivot+q@(foot.translation-pivot)+UP*dz
                    if not running and not jump and not flags[side][i]:
                        # Blend away from the ground pivot as the foot clears the tread.
                        spare=min(gap(p,ground,cfg) for p in moved)-cfg.tolerance-.002
                        dest.translation-=UP*min(max(0.,spare+dz),max(0.,dest.translation.z-foot.translation.z))
                    if opt.coordinated and swing[side][i] and not running:
                        # Ease the generated deep tuck toward leg extension
                        # in flight. Leave room for IK flexion and clearance.
                        thigh=pb['thigh_'+side]
                        calf=pb['calf_'+side]
                        hip=world@thigh.head+shift
                        length=sum((world.to_3x3()@b.vector).length for b in (thigh,calf))
                        reach=sqrt(max(0.,(.98*length)**2-(dest.translation-hip).xy.length_squared))
                        offset=dest.translation-(pivot+q@(foot.translation-pivot))
                        spare=min(gap(p+offset,ground,cfg) for p in moved)-cfg.tolerance-.005
                        amount=.23 if jump else .065
                        drop=min(spare,reach+dest.translation.z-hip.z,amount*swing[side][i]*gain*opt.transfer)
                        dest.translation-=UP*max(0.,drop)
                    if running:
                        dest.translation+=(UP*.165-forward*.10)*swing[side][i]*gain*opt.roll
                    targets[key]=dest.translation.copy()
                    m=local(ev,bone,dest)
                    values[key,loc][f]=m.translation.copy()
                    values[key,rot][f]=m.to_quaternion()
                    key='CTRL_arm_ik_'+side
                    bone=pb[key]
                    hand=world@bone.matrix
                    if any(not con.mute and con.influence>.0001 for con in bone.constraints):
                        raise ValueError('Disable hand follow first')
                    if not jump and not opt.coordinated:
                        upper,lower=pb['upperarm_'+side],pb['lowerarm_'+side]
                        shoulder=world@upper.head
                        d=hand.translation-shoulder
                        u,v=[(world.to_3x3()@b.vector).length for b in (upper,lower)]
                        # Vary the elbow through the swing instead of fixing the reach radius.
                        lead=max(-1.,min(1.,(d.dot(forward)-(.18 if running else .055))/.21))
                        bend=(94+18*lead) if running else (24+18*lead+9*lead**2)
                        reach=sqrt(u*u+v*v+2*u*v*cos(radians(bend)))
                        hand.translation=shoulder+shift+d.lerp(d.normalized()*reach,opt.arms*gain)
                    values[key,loc][f]=local(ev,bone,hand).translation.copy()
                    targets[key]=hand.translation.copy()
                goals.append(targets)
            ad.action=trial
            ad.action_slot=next(t for t in trial.slots if t.identifier==slot.identifier)
            def write(key):
                path,curves=channels[key]
                samples=values[key]
                if key[1]==rot:
                    for f in frames:
                        samples[f].make_compatible(samples[f-1] if f>cfg.start else Quaternion([curves[k].evaluate(f) for k in range(4)]))
                bake(rig,path,curves,samples,dimensions=len(curves))
            for key in keys:
                if values[key]:
                    write(key)
            if opt.coordinated:
                # Solve against the updated spine before orienting the hands.
                for i,f in enumerate(frames):
                    ev=evaluate(f)
                    for side in 'lr':
                        key='CTRL_arm_ik_'+side
                        target,pole=rhythm.arm(ev,side,phases[i],jump,running,opt.arms*gain,goals[i][key])
                        goals[i][key]=target
                        for name,point in [(key,target),('CTRL_arm_pole_'+side,pole)]:
                            b=ev.pose.bones[name]
                            mat=ev.matrix_world@b.matrix
                            mat.translation=point
                            values[name,loc][f]=local(ev,b,mat).translation.copy()
                for name in ('CTRL_arm_ik_','CTRL_arm_pole_'):
                    for side in 'lr':
                        write((name+side,loc))
            for i,f in enumerate(frames):
                ev=evaluate(f)
                for side in 'lr':
                    key='CTRL_arm_ik_'+side
                    hand=ev.pose.bones[key]
                    direction=(ev.matrix_world.to_3x3()@ev.pose.bones['lowerarm_'+side].vector).normalized()
                    rest=(ev.matrix_world.to_3x3()@hand.bone.vector).normalized()
                    q=rest.rotation_difference(direction)@ev.matrix_world.to_quaternion()@hand.bone.matrix_local.to_quaternion()
                    if opt.coordinated:
                        # Keep the thumb above a forward-pointing fist. The
                        # shortest arc from the T pose instead turns palms down.
                        root=ev.pose.bones['root']
                        lateral=(ev.matrix_world@root.matrix@root.bone.matrix_local.inverted()).to_quaternion()@V((1,0,0))
                        radial=direction.cross(lateral)
                        if radial.length>.1:
                            x=direction if side=='l' else -direction
                            y=-radial.normalized()
                            aligned=Matrix((x,y,x.cross(y))).transposed().to_quaternion()
                            q=q.slerp(aligned@hand.bone.matrix_local.to_quaternion(),opt.relax*gain)
                        bend=direction.cross(UP)
                        if bend.length>.01:
                            q=Quaternion(bend.normalized(),radians(-6*opt.relax*gain)*bend.length)@q
                    mat=q.to_matrix().to_4x4()
                    mat.translation=ev.matrix_world@hand.head
                    values[key,rot][f]=local(ev,hand,mat).to_quaternion()
            for side in 'lr':
                write(('CTRL_arm_ik_'+side,rot))
            try:
                previous=None
                peak=0.
                for i,f in enumerate(frames):
                    ev=evaluate(f)
                    previous=joints.check(ev,previous,wrists=True)
                    ground=ground_at(ctx,ev,opt)
                    sites=list(ph.soles(ev,cfg))
                    for side in 'lr':
                        z=min(gap(p,ground,cfg) for k,p in sites if k==side)
                        if z<-.001 or (z<=cfg.tolerance)!=flags[side][i]:
                            raise ValueError('Sole clearance or contact changed')
                    for key,(_,lower) in LIMBS.items():
                        error=(ev.matrix_world@ev.pose.bones[lower].tail-goals[i][key]).length
                        peak=max(peak,error)
                        if error>.0005:
                            raise ValueError(f'{key} missed by {error:.5f}')
                break
            except ValueError as exc:
                if gain==.35:
                    raise ValueError(f'Frame {f} · {exc}') from exc
        trial.name=source.name+' | Natural'
        source.use_fake_user=True
        trial.use_fake_user=True
        done=True
        return gain,peak
    finally:
        if not done:
            ad.action=source
            ad.action_slot=slot
            if trial:
                bpy.data.actions.remove(trial)
        s.frame_set(time,subframe=sub)


class Settings(bpy.types.PropertyGroup):
    coordinated: BoolProperty(name='Coordinate full body',default=False,
        description='Rebuild arm swing, elbow guides and torso on forward Zero Point steps or jumps')
    torso: FloatProperty(name='Hip and shoulder motion',default=.85,min=0,max=1)
    relax: FloatProperty(name='Relax hands',default=.9,min=0,max=1)
    terrain: BoolProperty(name='Use terrain mesh')
    roll: FloatProperty(name='Heel and toe roll',default=.85,min=0,max=1)
    arms: FloatProperty(name='Arm swing',default=1,min=0,max=1)
    ease: FloatProperty(name='Speed smoothing',default=.7,min=0,max=1)
    transfer: FloatProperty(name='Weight transfer',default=.65,min=0,max=1)


class MT_OT_natural(bpy.types.Operator):
    bl_idname='motion_tools.natural'
    bl_label='Natural Motion on Copy'
    bl_options={'UNDO'}

    @classmethod
    def poll(cls,ctx):
        return ph.supported(rig_for(ctx))

    def execute(self,ctx):
        try:
            gain,peak=polish(ctx,rig_for(ctx))
        except (ValueError,KeyError,RuntimeError) as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}
        self.report({'INFO'},f'Applied {gain:.0%} · peak IK error {peak:.5f} BU')
        return {'FINISHED'}


class MT_PT_natural(bpy.types.Panel):
    bl_label='Natural Motion'
    bl_idname='MT_PT_natural'
    bl_space_type='VIEW_3D'
    bl_region_type='UI'
    bl_category='Motion Tools'
    bl_order=-20

    @classmethod
    def poll(cls,ctx):
        return MT_OT_natural.poll(ctx)

    def draw(self,ctx):
        ui=self.layout
        opt=rig_for(ctx).mt_natural
        row=ui.row(align=True)
        row.prop(ctx.scene.mt_physics,'start')
        row.prop(ctx.scene.mt_physics,'end')
        row.operator('motion_tools.physics',text='Timeline').mode='RANGE'
        ui.prop(opt,'terrain')
        if opt.terrain:
            ui.prop(ctx.scene.mt_terrain,'mesh')
        for key in ('roll','arms','ease','transfer'):
            ui.prop(opt,key)
        ui.prop(opt,'coordinated')
        if opt.coordinated:
            ui.prop(opt,'torso')
            ui.prop(opt,'relax')
        ui.label(text='Reorients wrists along forearms')
        ui.operator('motion_tools.natural')


classes=(Settings,MT_OT_natural,MT_PT_natural)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.Object.mt_natural=PointerProperty(type=Settings)


def unregister():
    del bpy.types.Object.mt_natural
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
