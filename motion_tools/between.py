"""Editable two-pose interpolation for Zero Point IK controls."""
import bpy
import numpy as np
from bpy.props import EnumProperty,BoolProperty,FloatProperty,IntProperty,PointerProperty,StringProperty
from mathutils import Vector as V
from . import arc,physics
from .ghost import rig_for
from .posing import LIMBS,COG
from .proposals import ORDER

PRIMARY=(COG,*ORDER)
POLES=tuple(key.replace('_ik_','_pole_') for key in ORDER)
SPINES=('spine_01','spine_02','spine_03','CTRL_pelvis')


def read_pose(ctx,rig,f):
    ctx.scene.frame_set(f)
    r=rig.evaluated_get(ctx.evaluated_depsgraph_get())
    p=r.pose.bones
    for key,(_,lower) in LIMBS.items():
        if not any(c.type=='IK' and c.subtarget==key and c.target in (rig,r) and
                   c.influence>.999 and not c.mute for c in p[lower].constraints):
            raise ValueError(f'Enable all four IK chains at frame {f}')
        if any(not c.mute and c.influence>.0001 for c in p[key].constraints):
            raise ValueError(f'Disable follow constraints on {key}')
    before={n:p[n].matrix.copy() for n in p.keys()}
    xyz=np.array([p[n].head[:] for n in PRIMARY],dtype='f')
    loc={n:p[n].location.copy() for n in (*PRIMARY,*POLES)}
    rot={n:p[n].rotation_quaternion.copy() for n in (*PRIMARY,*SPINES)}
    bases={}
    for key in PRIMARY:
        bone=p[key]
        if not bone.parent or bone.parent.name!='root':
            raise ValueError('Expected root-parented IK controls')
        base=bone.parent.matrix@bone.parent.bone.matrix_local.inverted()@bone.bone.matrix_local
        bases[key]=base.to_3x3().inverted()
    soles=list(physics.soles(r,ctx.scene.mt_physics))
    return xyz,loc,rot,bases,soles,before


def control_paths(rig):
    pb=rig.pose.bones
    channels={}
    for prop,names in [('location',(*PRIMARY,*POLES)),('rotation_quaternion',(*PRIMARY,*SPINES))]:
        for n in names:
            bone=pb[n]
            if prop=='rotation_quaternion' and bone.rotation_mode!='QUATERNION':
                raise ValueError('Use quaternion rotations on '+n)
            channels[bone.path_from_id(prop)]=(n,prop)
    return channels


def control_keys(rig):
    ad=rig.animation_data
    if not ad or not ad.action or not ad.action_slot:
        return []
    paths=control_paths(rig)
    keys=set()
    for layer in ad.action.layers:
        for strip in layer.strips:
            bag=strip.channelbag(ad.action_slot)
            if bag:
                for fc in bag.fcurves:
                    if fc.data_path in paths and not fc.mute:
                        keys.update(int(k.co.x) for k in fc.keyframe_points if k.co.x.is_integer())
    return sorted(keys)


def validate(rig,opt):
    ad=rig.animation_data
    if not ad or not ad.action or not ad.action_slot or not rig.is_editable or ad.action.library:
        raise ValueError('Select an editable local action')
    action=ad.action
    if (ad.use_tweak_mode or any(not t.mute for t in ad.nla_tracks) or
            ad.action_influence!=1 or ad.action_blend_type!='REPLACE' or
            len(action.layers)!=1 or len(action.layers[0].strips)!=1):
        raise ValueError('Use a single full-strength action without active NLA')
    a,b=opt.start,opt.end
    if not 2<=b-a<=120:
        raise ValueError('Set two keys 2–120 frames apart')
    channels=control_paths(rig)
    bag=action.layers[0].strips[0].channelbag(ad.action_slot)
    if not bag:
        raise ValueError('Missing action channels')
    if any(d.data_path in channels for d in ad.drivers):
        raise ValueError('Driven controls are unsupported')
    keys=set()
    for fc in bag.fcurves:
        if fc.data_path not in channels:
            continue
        if fc.lock or fc.mute or fc.modifiers or fc.sampled_points:
            raise ValueError('Use editable control curves without modifiers')
        for k in fc.keyframe_points:
            f=k.co.x
            if a<f<b and not opt.replace:
                raise ValueError('Interior control keys found. Shorten the range or enable replacement on copy')
            if f in (a,b):
                keys.add(f)
    if len(keys)!=2:
        raise ValueError('Key a supported control at both ends first')
    return ad,channels


def plan(ctx,rig,opt,left,right):
    a,b=opt.start,opt.end
    x,y=left[0],right[0]
    pb=rig.pose.bones
    length=sum(pb[n].length for n in LIMBS[ORDER[2]])
    seconds=(b-a)*ctx.scene.render.fps_base/ctx.scene.render.fps
    if not np.isfinite(x).all() or not np.isfinite(y).all() or length<1e-5:
        raise ValueError('Invalid pose or leg scale')
    coeff=np.zeros((5,2,3))
    strength=opt.mix
    if strength and opt.recorded:
        from .recorded import curve
        coeff=curve(x/length,y/length,seconds)*length
    elif strength:
        try:
            coeff=arc.predict(x/length,y/length,seconds)*length
        except (OSError,ValueError,KeyError,RuntimeError):
            strength=0.
    locked=set()
    steps=set()
    for i in (3,4):
        key=PRIMARY[i]
        travel=np.linalg.norm(y[i]-x[i])
        points=[(p,q) for (side,p),(_,q) in zip(left[4],right[4]) if side==key[-1]]
        if opt.pin and max((p-q).length for p,q in points)<.0005:
            locked.add(key)
        elif travel>.035 and np.linalg.norm((y[i]-x[i])[:2])>.035:
            steps.add(key)
    return coeff,strength,locked,steps


def interpolate(left,right,plan,opt,strength):
    coeff,_,locked,steps=plan
    frames={}
    for f in range(opt.start,opt.end+1):
        t=(f-opt.start)/(opt.end-opt.start)
        u=t+opt.ease*(t*t*(3-2*t)-t)
        bell,skew=arc.basis(u)
        values={}
        for n,p in left[1].items():
            values[n,'location']=p.lerp(right[1][n],u)
        for n,p in left[2].items():
            q=right[2][n]
            if p.dot(q)<0:
                raise ValueError('Make the two quaternion keys compatible on '+n)
            values[n,'rotation_quaternion']=p.slerp(q,u) if f<opt.end else q.copy()
        for i,key in enumerate(PRIMARY):
            if key in locked:
                continue
            delta=V((bell*coeff[i,0]+skew*coeff[i,1])*strength)
            if key in steps:
                delta.z=max(delta.z,opt.lift*bell)
            values[key,'location']+=left[3][key]@delta
        frames[f]=values
    return frames


def bake(rig,channels,frames,opt):
    ad=rig.animation_data
    action=ad.action
    pb=rig.pose.bones
    bag=action.layers[0].strips[0].channelbag(ad.action_slot)
    curves={(fc.data_path,fc.array_index):fc for fc in bag.fcurves}
    for path,key in channels.items():
        n,prop=key
        for axis,first in enumerate(frames[opt.start][key]):
            fc=curves.get((path,axis))
            if not fc and all(abs(values[key][axis]-first)<1e-7 for values in frames.values()):
                continue
            if not fc:
                fc=action.fcurve_ensure_for_datablock(rig,path,index=axis)
            inside=any(opt.start<k.co.x<opt.end for k in fc.keyframe_points)
            if not inside and all(abs(values[key][axis]-first)<1e-7 for values in frames.values()):
                continue
            bone=pb[n]
            locks=bone.lock_location if prop=='location' else (bone.lock_rotation_w,*bone.lock_rotation)
            if locks[axis]:
                raise ValueError('Unlock edited channels on '+n)
            # Keep the outside half of each boundary handle unchanged.
            for point in reversed(list(fc.keyframe_points)):
                if opt.start<point.co.x<opt.end:
                    fc.keyframe_points.remove(point,fast=True)
            for point in fc.keyframe_points:
                if point.co.x==opt.start:
                    point.handle_left_type='FREE'
                if point.co.x==opt.end:
                    point.handle_right_type='FREE'
            for f,values in frames.items():
                point=fc.keyframe_points.insert(f,values[key][axis],options={'FAST'})
                if f<opt.end:
                    point.interpolation='LINEAR'
                if opt.start<f<opt.end:
                    point.type='BREAKDOWN'
            fc.update()
    action.update_tag()
    rig.update_tag()


class Rejected(ValueError):
    pass


def check(ctx,rig,opt,left,right,locked):
    worst=0.
    for f in range(opt.start,opt.end+1):
        row=read_pose(ctx,rig,f)
        mats=row[5]
        if max(abs(e) for vec in (mats['root']-left[5]['root']) for e in vec)>.0001:
            raise ValueError('Use a stationary root and animate the body control')
        if f in (opt.start,opt.end):
            ref=left if f==opt.start else right
            if any(max(abs(v) for vec in (matrix-ref[5][n]) for v in vec)>.0001 for n,matrix in mats.items()):
                raise ValueError('Endpoint pose changed. Check unsupported channels')
        for key,(_,low) in LIMBS.items():
            tail=mats[low]@V((0,rig.data.bones[low].length,0))
            if (tail-mats[key].translation).length>.0005:
                raise Rejected(f'Unreachable {key} at frame {f}')
        for (side,p),(_,q) in zip(left[4],row[4]):
            if 'CTRL_leg_ik_'+side in locked:
                worst=max(worst,(p-q).length)
        if worst>.0006:
            raise Rejected('Foot lock failed. Check root or toe animation')
    return worst


def generate(ctx,rig,opt):
    ad,channels=validate(rig,opt)
    old,slot=ad.action,ad.action_slot
    s=ctx.scene
    frame,sub=s.frame_current,s.frame_subframe
    try:
        left=read_pose(ctx,rig,opt.start)
        right=read_pose(ctx,rig,opt.end)
        params=plan(ctx,rig,opt,left,right)
        _,strength,locked,_=params
        last=None
        for mix in ([strength,strength*.5,0.] if strength else [0.]):
            trial=old.copy()
            keep=False
            try:
                trial.use_fake_user=False
                trial.name=old.name+' | Inbetweens'
                ad.action=trial
                ad.action_slot=next(v for v in trial.slots if v.identifier==slot.identifier)
                bake(rig,channels,interpolate(left,right,params,opt,mix),opt)
                drift=check(ctx,rig,opt,left,right,locked)
                keep=True
                return old,trial,mix,len(locked),drift
            except Rejected as exc:
                last=exc
            finally:
                if not keep:
                    ad.action=old
                    ad.action_slot=slot
                    bpy.data.actions.remove(trial)
        raise last
    finally:
        s.frame_set(frame,subframe=sub)


class MT_Between(bpy.types.PropertyGroup):
    start: IntProperty(name='Start',default=1)
    end: IntProperty(name='End',default=17)
    ease: FloatProperty(name='Ease in and out',subtype='FACTOR',default=.65,min=0,max=1)
    recorded: BoolProperty(name='Use CMU motion examples',default=False)
    mix: FloatProperty(name='Learned arc',subtype='FACTOR',default=1,min=0,max=1)
    pin: BoolProperty(name='Check planted feet',default=True)
    lift: FloatProperty(name='Step lift',subtype='DISTANCE',min=0,max=.35,default=.08)
    replace: BoolProperty(name='Replace interior keys on copy',default=False)
    source: PointerProperty(type=bpy.types.Action)
    trial: PointerProperty(type=bpy.types.Action)
    slot: StringProperty()
    summary: StringProperty()


class MT_OT_between(bpy.types.Operator):
    bl_idname='motion_tools.between'
    bl_label='Inbetween Poses'
    bl_options={'UNDO'}
    mode: EnumProperty(items=[(v,v.title(),'') for v in ('RANGE','PREVIEW','KEEP','CANCEL')])

    @classmethod
    def poll(cls,ctx):
        return physics.supported(rig_for(ctx))

    def execute(self,ctx):
        rig=rig_for(ctx)
        opt=rig.mt_between
        ad=rig.animation_data
        try:
            if self.mode in ('KEEP','CANCEL'):
                if not opt.trial or not opt.source:
                    raise ValueError('No preview on this armature')
                trial,old=opt.trial,opt.source
                if self.mode=='CANCEL':
                    if ad and ad.action==trial:
                        ad.action=old
                        ad.action_slot=next(sl for sl in old.slots if sl.identifier==opt.slot)
                else:
                    old.use_fake_user=True
                    trial.use_fake_user=True
                opt.trial=None
                opt.source=None
                opt.summary=''
                if self.mode=='CANCEL' and not trial.users:
                    bpy.data.actions.remove(trial)
                ctx.view_layer.update()
            elif opt.trial or rig.mt_advanced.trial:
                raise ValueError('Keep or discard the existing preview first')
            elif self.mode=='RANGE':
                f=ctx.scene.frame_current
                keys=control_keys(rig)
                past=[k for k in keys if k<=f]
                future=[k for k in keys if k>f]
                if not past or not future:
                    raise ValueError('Place the playhead between two keys')
                opt.start,opt.end=past[-1],future[0]
            else:
                opt.slot=ad.action_slot.identifier if ad and ad.action_slot else ''
                old,trial,mix,count,drift=generate(ctx,rig,opt)
                opt.source=old
                opt.trial=trial
                opt.summary=('CMU · ' if opt.recorded and mix else '')+f'Arc {mix:.0%} · {count} foot locks · {drift:.6f} BU drift'
                self.report({'INFO'},opt.summary)
        except (ValueError,KeyError,StopIteration,RuntimeError) as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}
        return {'FINISHED'}


class MT_PT_between(bpy.types.Panel):
    bl_idname='MT_PT_between'
    bl_label='Inbetween Poses'
    bl_space_type='VIEW_3D'
    bl_region_type='UI'
    bl_category='Motion Tools'

    @classmethod
    def poll(cls,ctx):
        return MT_OT_between.poll(ctx)

    def draw(self,ctx):
        opt=rig_for(ctx).mt_between
        ui=self.layout
        if opt.trial:
            ui.label(text=opt.summary)
            ui.label(text='Play or scrub the action copy')
            ui.operator('motion_tools.between',text='Keep Editable Action').mode='KEEP'
            ui.operator('motion_tools.between',text='Discard Preview').mode='CANCEL'
            return
        ui.operator('motion_tools.between',text='Find Surrounding Keys').mode='RANGE'
        row=ui.row(align=True)
        row.prop(opt,'start')
        row.prop(opt,'end')
        ui.prop(opt,'recorded')
        ui.prop(opt,'mix',text='Recorded arc' if opt.recorded else 'Learned arc')
        for field in ('ease','lift','pin','replace'):
            ui.prop(opt,field)
        ui.operator('motion_tools.between',text='Preview Inbetweens').mode='PREVIEW'


classes=(MT_Between,MT_OT_between,MT_PT_between)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.Object.mt_between=PointerProperty(type=MT_Between)


def unregister():
    arc.weights.cache_clear()
    del bpy.types.Object.mt_between
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
