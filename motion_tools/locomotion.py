"""Step-aware correction for straight Zero Point walks and runs."""
from math import radians, sqrt
from statistics import median
import bpy
from mathutils import Quaternion, Vector as V
from bpy.props import FloatProperty, BoolProperty, StringProperty, PointerProperty
from . import stride_pose, advanced as adv, physics as ph, dynamics as dyn
from .posing import COG, LIMBS
from .lock import validate, location_curves, bake
from .ghost import rig_for

CHEST='spine_03'


def steps(rows):
    events=[]
    for side in 'LR':
        flags=[side in r.pose.feet for r in rows]
        for first,last in adv.runs(flags):
            if first and (last>first or first==len(rows)-1):
                events.append((first,side))
    events.sort()
    if len(events)<2 or any(a==b or left==right for (a,left),(b,right) in zip(events,events[1:])):
        raise ValueError('Include at least two alternating landings')
    return events


def forecast(events):
    intervals=[b[0]-a[0] for a,b in zip(events,events[1:])]
    period=median(intervals[-4:])
    return period,events[-1][0]+round(period),'R' if events[-1][1]=='L' else 'L'


def corridor(rows,events):
    # Compare with the convex hull of current and upcoming contacts, separately
    # from the unchanged instantaneous support test.
    errors=[]
    for i,row in enumerate(rows):
        if row.margin is None:
            continue
        upcoming=next((j for j,_ in events if j>i),None)
        poly=row.pose.polygon
        if upcoming is not None:
            poly=ph.hull(poly+rows[upcoming].pose.polygon)
        margin=ph.margin(poly,row.prediction)
        if margin is not None:
            errors.append(min(margin,0.))
    return sum(x<0 for x in errors),sqrt(sum(x*x for x in errors))


def channels(rig,cfg,opt):
    ad=rig.animation_data
    result={}
    for name in [COG,*LIMBS] if opt.stride!=1 or (opt.speed and not opt.terrain) else [COG]:
        if name.startswith('CTRL_arm') and any(con.type!='CHILD_OF' for con in rig.pose.bones[name].constraints):
            raise ValueError('Unsupported hand constraint')
        _,path,curves=validate(rig,rig.pose.bones[name],cfg.start,cfg.end,inactive_hand=name.startswith('CTRL_arm'))
        if len(curves)!=3:
            raise ValueError('Key all location axes on '+name)
        result[name]=(path,curves)
    for name in (COG,CHEST):
        bone=rig.pose.bones[name]
        path=bone.path_from_id('rotation_quaternion')
        curves=location_curves(ad.action,ad.action_slot,path)
        if (bone.rotation_mode!='QUATERNION' or bone.lock_rotation_w or any(bone.lock_rotation)
            or len(curves)!=4 or any(fc.data_path==path for fc in ad.drivers)
            or any(fc.lock or fc.mute or fc.modifiers or fc.sampled_points or not fc.keyframe_points
                   or fc.extrapolation!='CONSTANT' or any(not k.co.x.is_integer() for k in fc.keyframe_points)
                   or max(cfg.end,fc.range()[1])-min(cfg.start,fc.range()[0])>20000 for fc in curves.values())):
            raise ValueError('Use four editable quaternion channels on '+name)
        result[name+' yaw']=(path,curves)
    return result


def plan(ctx,rig,rows,period,forward,opt,stride):
    s=ctx.scene
    start=s.mt_physics.start
    count=len(rows)
    radius=max(2,min(16,round(period*.55)))
    side=V((-forward.y,forward.x,0))
    desired=[]
    balance=dyn.plan(rows,s)
    running=any(r.pose.state=="No contact" for r in rows)
    for i,row in enumerate(rows):
        # Reduce speed surges along the path without flattening vertical bounce.
        center=row.pose.center
        window=[rows[max(0,min(count-1,j))].pose.center for j in range(i-radius,i+radius+1)]
        along=(sum(window,V())/len(window)-center).dot(forward)
        lateral=0.
        if row.pose.feet in ('L','R'):
            foot=adv.center(row,row.pose.feet.lower())
            lateral=(foot-center).dot(side)
        desired.append((along,lateral))
    result=[]
    for i,row in enumerate(rows):
        s.frame_set(start+i)
        ev=rig.evaluated_get(ctx.evaluated_depsgraph_get())
        pb=ev.pose.bones
        fade=min(1.,i/radius,(count-1-i)/radius)
        smooth=sum(desired[max(0,min(count-1,i+j))][1]*w for j,w in zip(range(-3,4),(1,2,3,4,3,2,1)))/16
        shift=(forward*desired[i][0]*opt.smooth+side*smooth*opt.transfer)*fade
        if shift.length>.08:
            shift.length=.08
        lead=(row.tips['CTRL_leg_ik_l']-row.tips['CTRL_leg_ik_r']).dot(forward)
        yaw=-radians(opt.turn)*max(-1.,min(1.,lead/.38))*fade
        local={COG:row.local@shift+balance[i]*(.25 if running else 1.)}
        offsets={}
        if stride!=1:
            if any(not con.mute and con.influence>.0001 for key in LIMBS for con in pb[key].constraints):
                raise ValueError('Disable follow constraints before changing stride')
            travel=(row.pose.center-rows[0].pose.center).dot(forward)
            for key in [COG,*LIMBS]:
                distance=travel
                if key.startswith('CTRL_leg'):
                    distance=(row.tips[key]-rows[0].tips[key]).dot(forward)
                delta=forward*(distance*(stride-1))
                bone=pb[key]
                basis=bone.bone.matrix_local
                if bone.parent:
                    basis=bone.parent.matrix@bone.parent.bone.matrix_local.inverted()@basis
                local[key]=local.get(key,V())+(ev.matrix_world@basis).to_3x3().inverted()@delta
                if key!=COG:
                    offsets[key]=delta
        for name,amount in [(COG,yaw),(CHEST,-1.8*yaw)]:
            world=(ev.matrix_world@pb[name].matrix).to_quaternion()
            local[name+' yaw']=(world.inverted()@V((0,0,1)),amount)
        result.append((local,offsets))
    return result


def apply(rig,start,data,controls,gain):
    for name,(path,curves) in controls.items():
        values={}
        for f,(local,_) in enumerate(data,start):
            base=[curves[k].evaluate(f) for k in range(len(curves))]
            if len(base)==4:
                axis,angle=local[name]
                values[f]=Quaternion(base)@Quaternion(axis,gain*angle)
            else:
                values[f]=V(base)+local[name]*gain
        bake(rig,path,curves,values,dimensions=len(curves))


def verify(before,after,data,gain,wrists=None):
    peak=0.
    for i,(a,b,(_,offsets)) in enumerate(zip(before,after,data)):
        if (a.pose.feet!=b.pose.feet or not b.knees_ok or b.pose.clearance<min(-.0006,a.pose.clearance-.0001)
                or (a.margin is None)!=(b.margin is None)):
            raise ValueError('Contact, knee or clearance check failed')
        for k,p in a.tips.items():
            goal=wrists[i][k] if wrists and k in wrists[i] else p+offsets.get(k,V())*gain
            peak=max(peak,(goal-b.tips[k]).length)
        if any(depth>a.hits.get(key,(0,None))[0]+.001 for key,(depth,_) in b.hits.items()):
            raise ValueError('Collision depth increased')
    if peak>.0005:
        raise ValueError(f'IK target missed by {peak:.5f} BU')
    return peak


def preview(ctx,rig):
    s=ctx.scene
    cfg=s.mt_physics
    opt=rig.mt_gait
    state=rig.mt_advanced
    if state.trial or rig.mt_between.trial:
        raise ValueError('Finish the active preview first')
    if not 3<=cfg.end-cfg.start<=600:
        raise ValueError('Choose 4–601 frames')
    terrain=s.mt_terrain if opt.terrain else None
    if terrain and (not terrain.mesh or terrain.mesh.find_armature()==rig or opt.stride!=1):
        raise ValueError('Use a separate terrain mesh and 1.0 stride on fitted terrain')
    controls=channels(rig,cfg,opt)
    ad=rig.animation_data
    source,slot=ad.action,ad.action_slot
    time,sub=s.frame_current,s.frame_subframe
    trial=None
    accepted=False
    try:
        before=dyn.measure(ctx,rig,True,contacts=True,terrain=terrain)
        events=steps(before)
        period,next_frame,next_side=forecast(events)
        forward=before[-1].pose.center-before[0].pose.center
        forward.z=0
        if forward.length<.1:
            raise ValueError('Choose a travelling walk or run')
        stride=opt.stride
        if not terrain and opt.speed>0:
            seconds=(len(before)-1)*s.render.fps_base/s.render.fps
            stride=max(.7,min(1.25,opt.speed*seconds/forward.length))
        forward.normalize()
        data=plan(ctx,rig,before,period,forward,opt,stride)
        original=corridor(before,events)
        reason='No improvement within balance limits'
        for gain in (1.,.5,.25,.125):
            trial=source.copy()
            trial.use_fake_user=False
            ad.action=trial
            ad.action_slot=next(t for t in trial.slots if t.identifier==slot.identifier)
            apply(rig,cfg.start,data,controls,gain)
            wrists=None
            if opt.rebuild:
                wrists=stride_pose.rebuild(ctx,rig,forward,period,any(r.pose.state=='No contact' for r in before))
            after=dyn.measure(ctx,rig,True,contacts=True,terrain=terrain)
            try:
                peak=verify(before,after,data,gain,wrists)
                current=corridor(after,events)
                if (dyn.score(after)>dyn.score(before)+1e-5 or current[1]>original[1]+1e-5
                        or current[0]>original[0] or dyn.outside(after)>dyn.outside(before)):
                    raise ValueError('No improvement within balance limits')
                if max((a.pose.center-b.pose.center).length for a,b in zip(before,after))<1e-6:
                    raise ValueError('No measurable change')
                break
            except ValueError as exc:
                reason=str(exc)
                ad.action=source
                ad.action_slot=slot
                bpy.data.actions.remove(trial)
                trial=None
        if not trial:
            raise ValueError(reason)
        trial.name=source.name+' | Locomotion'
        fps=s.render.fps/s.render.fps_base
        air=sum(r.pose.state=='No contact' for r in before)
        state.paths.clear()
        edges={i for i,_ in events}
        for i,(a,b) in enumerate(zip(before,after)):
            sample=state.paths.add()
            sample.before=a.pose.center
            sample.after=b.pose.center
            sample.boundary=i in edges
            sample.status=f"Support   {b.pose.feet or 'Air'}"
        state.first=cfg.start
        state.summary='\n'.join([
            f"{len(events)} landings · {air} air frames",
            f"{60*fps/period:.0f} steps/min · Next {next_side} ≈ {cfg.start+next_frame}",
            f"Stride ×{1+gain*(stride-1):.3f} · Response {gain:.0%}",
            f"Outside support   {dyn.outside(before)} → {dyn.outside(after)}",
            f"Balance excess   {dyn.score(before):.3f} → {dyn.score(after):.3f}",
            f"Outside step path   {original[0]} → {current[0]}",
            f"Step excess   {original[1]:.3f} → {current[1]:.3f}",
            f"Peak IK error   {peak:.5f} BU"])
        opt.landings=','.join(f'{cfg.start+i}:{side}' for i,side in events)
        state.slot=slot.identifier
        state.source=source
        state.trial=trial
        state.show_before=cfg.show
        cfg.show=True
        accepted=True
        return before,after,events,peak,gain
    finally:
        if not accepted:
            ad.action=source
            ad.action_slot=slot
            if trial:
                bpy.data.actions.remove(trial)
        s.frame_set(time,subframe=sub)


class GaitSettings(bpy.types.PropertyGroup):
    terrain: BoolProperty(name='Already fitted to terrain',default=False)
    rebuild: BoolProperty(name='Rebuild posture and arm swing',default=True,
                          description='Replace arm animation, pelvis position and IK pole paths for forward strides')
    smooth: FloatProperty(name='Smooth forward speed',min=0,max=1,default=.7,subtype='FACTOR')
    transfer: FloatProperty(name='Weight over stance foot',min=0,max=1,default=.55,subtype='FACTOR')
    turn: FloatProperty(name='Pelvis turn (degrees)',min=0,max=10,default=3.)
    speed: FloatProperty(name='Target speed (BU/s)',min=0,max=20,default=0,
                         description='Zero uses manual stride. Otherwise estimate a scale from center travel and clip duration')
    stride: FloatProperty(name='Stride scale',min=.7,max=1.25,default=1.)
    landings: StringProperty()


class MT_OT_gait(bpy.types.Operator):
    bl_idname='motion_tools.gait'
    bl_label='Preview Locomotion'
    bl_options={'UNDO'}

    @classmethod
    def poll(cls,ctx):
        return ph.supported(rig_for(ctx))

    def execute(self,ctx):
        try:
            preview(ctx,rig_for(ctx))
        except (ValueError,RuntimeError,KeyError) as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}
        ph.redraw(ctx)
        return {'FINISHED'}


class MT_PT_gait(bpy.types.Panel):
    bl_label='Locomotion'
    bl_idname='MT_PT_gait'
    bl_space_type='VIEW_3D'
    bl_region_type='UI'
    bl_category='Motion Tools'
    bl_order=-15

    @classmethod
    def poll(cls,ctx):
        return MT_OT_gait.poll(ctx)

    def draw(self,ctx):
        rig=rig_for(ctx)
        opt=rig.mt_gait
        cfg=ctx.scene.mt_physics
        ui=self.layout
        if opt.landings and rig.mt_advanced.trial:
            adv.MT_PT_advanced.draw(self,ctx)
            row=None
            for i,event in enumerate(opt.landings.split(',')[:12]):
                if i%2==0:
                    row=ui.row(align=True)
                f,side=event.split(':')
                row.operator('motion_tools.support_frame',text=f'{side} lands {f}').frame=int(f)
            return
        row=ui.row(align=True)
        row.prop(cfg,'start')
        row.prop(cfg,'end')
        row.operator('motion_tools.physics',text='Timeline').mode='RANGE'
        ui.prop(opt,'terrain')
        if opt.terrain:
            ui.prop(ctx.scene.mt_terrain,'mesh')
        else:
            ui.prop(opt,'speed')
        if (not opt.terrain and not opt.speed) or (opt.terrain and opt.stride!=1):
            ui.prop(opt,'stride')
        ui.prop(opt,'rebuild')
        for key in ('smooth','transfer','turn'):
            ui.prop(opt,key)
        ui.operator('motion_tools.gait')
        ui.label(text='For posing, use Auto Pose → Drag to Pose')
        ui.label(text='Space keys and advances the frame')


classes=(GaitSettings,MT_OT_gait,MT_PT_gait)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.Object.mt_gait=PointerProperty(type=GaitSettings)


def unregister():
    del bpy.types.Object.mt_gait
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
