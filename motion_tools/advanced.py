"""Flat and terrain multi-flight correction and stance cleanup on a temporary action."""
from itertools import groupby
from math import sqrt,isfinite
import bpy
from bpy.props import BoolProperty,FloatProperty,IntProperty,PointerProperty,StringProperty,EnumProperty,CollectionProperty,FloatVectorProperty
from mathutils import Vector as V
from . import dynamics as dyn,physics as ph
from .posing import COG,SPINE
from mathutils import Quaternion
from math import degrees
from .ghost import rig_for
from .lock import validate,bake,location_curves


def measure(ctx,rig):
    return dyn.measure(ctx,rig,True,contacts=True,terrain=ctx.scene.mt_terrain if rig.mt_advanced.terrain else None)


def runs(flags):
    for active,group in groupby(range(len(flags)),flags.__getitem__):
        if active:
            ids=list(group)
            yield ids[0],ids[-1]


def flights(rows,minimum):
    air=[r.pose.state=='No contact' for r in rows]
    return [(i-1,j+1) for i,j in runs(air)
            if i>0 and j<len(rows)-1 and j-i+1>=minimum
            and rows[i-1].pose.feet and rows[j+1].pose.feet]


def paths(rows,spans,fps,g):
    goals=[r.pose.center.copy() for r in rows]
    for a,b in spans:
        for i in range(a+1,b):
            goals[i]=ph.flight(goals[a],goals[b],(b-a)/fps,g,(i-a)/(b-a))
    return goals


def transition(rows,spans,fps):
    """RMS change in horizontal COM velocity at ground/flight boundaries."""
    values=[]
    for a,b in spans:
        for i in (a,b):
            if 0<i<len(rows)-1:
                incoming=rows[i].pose.center-rows[i-1].pose.center
                outgoing=rows[i+1].pose.center-rows[i].pose.center
                values.append((outgoing-incoming).xy.length_squared)
    return fps*sqrt(sum(values)/max(1,len(values)))


def footprint(row,side):
    return row.sites[:6] if side=='l' else row.sites[6:]


def center(row,side):
    return sum(footprint(row,side),V())/6


def plants(rows,cfg,opt,fps):
    result=[]
    for side in 'lr':
        flat=[all(abs(p.z-cfg.floor)<=cfg.tolerance for p in footprint(r,side)) for r in rows]
        for a,b in runs(flat):
            if b-a<2:
                continue
            samples=[center(r,side) for r in rows[a:b+1]]
            # Avoid moving the first or last frame of a take.
            ref=b if b==len(rows)-1 and a else a
            anchor=center(rows[ref],side)
            drift=max((p-anchor).xy.length for p in samples)
            speed=max((p-q).xy.length for p,q in zip(samples,samples[1:]))*fps
            if drift>opt.slip or speed>opt.speed:
                continue
            if a==0 and b==len(rows)-1 and (samples[0]-samples[-1]).xy.length>.0005:
                continue
            # Ignore pivots and toe rolls, which cannot be repaired by XY translation.
            shape=footprint(rows[ref],side)
            turn=max(((p-q)-(c-anchor)).length for i,c in enumerate(samples,a)
                     for p,q in zip(footprint(rows[i],side),shape))
            if turn<.003:
                result.append((side,a,b,anchor))
    return result


def slip_error(rows,spans):
    return max(((center(rows[i],side)-anchor).xy.length
                for side,a,b,anchor in spans for i in range(a,b+1)),default=0.)


def lock_feet(ctx,rig,rows,spans,source,slot):
    s=ctx.scene
    cfg=s.mt_physics
    for side in 'lr':
        offsets={}
        for foot,a,b,anchor in spans:
            if foot!=side:
                continue
            for i in range(a,b+1):
                delta=anchor-center(rows[i],side)
                delta.z=0
                if i not in (0,len(rows)-1) and delta.length>.00015:
                    offsets[i]=delta
        if not offsets:
            continue
        name='CTRL_leg_ik_'+side
        _,path,curves=validate(rig,rig.pose.bones[name],cfg.start,cfg.end)
        if len(curves)!=3:
            raise ValueError('Key all foot location channels before cleanup')
        values={}
        for i in range(len(rows)):
            f=cfg.start+i
            s.frame_set(f)
            ev=rig.evaluated_get(ctx.evaluated_depsgraph_get())
            bone=ev.pose.bones[name]
            mat=ev.matrix_world@bone.matrix
            if i in offsets:
                mat.translation+=offsets[i]
            values[f]=ev.convert_space(pose_bone=bone,matrix=mat,from_space='WORLD',to_space='LOCAL').translation.copy()
        # Read from the untouched source, never from a curve being rewritten.
        bake(rig,path,location_curves(source,slot,path),values)


def compensation(s,rows,spans,opt,carry_scale=1.):
    fps=s.render.fps/s.render.fps_base
    shifts=dyn.plan(rows,s) if opt.balance else [V() for _ in rows]
    # Keep the contact frames that define the arc fixed. On the ground,
    # carry part of the incoming velocity into a smoothly decaying pulse.
    edges={i for pair in spans for i in pair}
    for i in edges:
        shifts[i]=V()
    for a,b in spans:
        for edge,step in ((a,-1),(b,1)):
            if edge+step<=0 or edge+step>=len(rows)-1:
                continue
            boundary=rows[edge].pose.center
            air=(boundary-rows[edge-step].pose.center)*fps
            ground=(rows[edge+step].pose.center-boundary)*fps
            diff=(air-ground)*opt.carry*carry_scale
            diff.z=min(0.,air.z-ground.z)*opt.absorb if step==1 else 0.
            n=1
            while n<=opt.window:
                i=edge+n*step
                if i<=0 or i>=len(rows)-1 or i in edges or not rows[i].pose.feet:
                    break
                n+=1
            for j in range(1,n):
                i=edge+step*j
                pulse=diff*(j/fps)*(1-j/n)**2
                if pulse.length>opt.max_pulse:
                    pulse.length=opt.max_pulse
                shifts[i]+=rows[i].local@pulse
    return shifts


def verify(before,after,spans,plants_list,targets):
    if slip_error(after,plants_list)>.00065:
        raise ValueError('A foot could not reach its plant')
    free={i for first,last in spans for i in range(first+1,last)}
    allowed={(i,'CTRL_leg_ik_'+side) for side,first,last,_ in plants_list for i in range(first,last+1)}
    edges={i for pair in spans for i in pair}
    for i,(a,b) in enumerate(zip(before,after)):
        if i not in edges and a.margin is not None and a.margin>=0 and (b.margin is None or b.margin<-.0001):
            raise ValueError('A new grounded balance warning appeared')
        if i not in free:
            for k,p in a.tips.items():
                if (i,k) not in allowed and (p-b.tips[k]).length>.0005:
                    raise ValueError('A pinned wrist or ankle moved')
        if not all(isfinite(v) for v in b.pose.center):
            raise ValueError('Invalid pose sample')
        if a.pose.feet!=b.pose.feet or b.pose.clearance<min(a.pose.clearance,-.0005)-.0005:
            raise ValueError('Correction changed contact or lowered a sole through the floor')
        if any(depth>a.hits.get(key,(0,None))[0]+.001 for key,(depth,_) in b.hits.items()):
            raise ValueError('A collision worsened during correction')
        if i in (0,len(before)-1) and (b.pose.center-a.pose.center).length>.0005:
            raise ValueError('Range endpoint changed')
    for a,b in spans:
        for i in range(a,b+1):
            if (after[i].pose.center-targets[i]).length>.0001:
                raise ValueError('The final pose missed the target flight')


def lean(ctx,rig,rows,shifts,strength):
    """Counter-rotate the keyed lower spine against horizontal pelvis travel."""
    if not strength:
        return 0.
    ad=rig.animation_data
    bone=rig.pose.bones[SPINE]
    path=bone.path_from_id('rotation_quaternion')
    curves=location_curves(ad.action,ad.action_slot,path)
    if (len(curves)!=4 or bone.rotation_mode!='QUATERNION' or bone.lock_rotation_w
            or any(bone.lock_rotation) or any(fc.data_path==path for fc in ad.drivers)
            or any(fc.lock or fc.mute or fc.modifiers or fc.sampled_points or not fc.keyframe_points
                   or fc.extrapolation!='CONSTANT' or fc.range()[1]-fc.range()[0]>20000
                   or any(not k.co.x.is_integer() for k in fc.keyframe_points) for fc in curves.values())):
        return 0.
    start=ctx.scene.mt_physics.start
    values={}
    peak=0.
    for i,(row,shift) in enumerate(zip(rows,shifts)):
        f=start+i
        q=Quaternion([curves[k].evaluate(f) for k in range(4)])
        delta=row.local.inverted()@shift
        axis=V((delta.y,-delta.x,0))
        angle=min(.105,axis.length*1.6)*strength
        if angle>1e-6:
            ctx.scene.frame_set(f)
            ev=rig.evaluated_get(ctx.evaluated_depsgraph_get())
            world=(ev.matrix_world@ev.pose.bones[SPINE].matrix).to_quaternion()
            q=q@Quaternion(world.inverted()@axis,angle)
            peak=max(peak,angle)
        values[f]=q
    if peak:
        # Source channels belong to the current trial. Freeze their samples first.
        first=min(start,min(int(fc.range()[0]) for fc in curves.values()))
        last=max(start+len(rows)-1,max(int(fc.range()[1]) for fc in curves.values()))
        if last-first>20000:
            raise ValueError('Spine keys span over 20,000 frames')
        for f in range(first,last+1):
            if f not in values:
                values[f]=tuple(curves[k].evaluate(f) for k in range(4))
        bake(rig,path,curves,values,dimensions=4)
    return degrees(peak)


def checks(rows,targets,locks,reference,spans):
    """Share of frames passing the sampled motion checks."""
    in_flight={i for a,b in spans for i in range(a+1,b)}
    failed=set()
    for i,(r,p) in enumerate(zip(rows,targets)):
        if ((r.margin or 0)<0 or r.pose.clearance<-.0006 or r.pose.state=='Narrow contact'
                or r.pose.feet!=reference[i].pose.feet
                or (i in in_flight and (r.pose.center-p).length>.001)):
            failed.add(i)
    for side,a,b,anchor in locks:
        failed.update(i for i in range(a,b+1) if (center(rows[i],side)-anchor).xy.length>.00065)
    return 1-len(failed)/len(rows)


def generate(ctx,rig):
    s=ctx.scene
    cfg,opt=s.mt_physics,rig.mt_advanced
    fps=s.render.fps/s.render.fps_base
    g=ph.gravity(s,cfg)
    if not 2<=cfg.end-cfg.start<=600:
        raise ValueError('Choose 3–601 frames')
    ad,_,_=validate(rig,rig.pose.bones[COG],cfg.start,cfg.end)
    original,slot=ad.action,ad.action_slot
    time,sub=s.frame_current,s.frame_subframe
    temps=[]
    result=None
    try:
        if opt.terrain:
            from . import terrain
            if not s.mt_terrain.mesh or s.mt_terrain.mesh.find_armature()==rig:
                raise ValueError('Choose a separate terrain mesh')
        draft=measure(ctx,rig)
        before=draft
        fitted=None
        if opt.terrain:
            fitted=terrain.solve(ctx,rig,True,plant_speed=opt.speed,preview=True)
            temps.append(ad.action)
            before=measure(ctx,rig)
        spans=flights(before,opt.minimum) if opt.flight else []
        locks=plants(before,cfg,opt,fps) if opt.plants and not opt.terrain else []
        drift=slip_error(before,locks)
        work=ad.action.copy()
        work.use_fake_user=False
        temps.append(work)
        ad.action=work
        ad.action_slot=next(t for t in work.slots if t.identifier==slot.identifier)
        rows=before
        if drift>.00015:
            lock_feet(ctx,rig,before,locks,original,slot)
            rows=measure(ctx,rig)
        targets=paths(rows,spans,fps,g)
        change=max((r.pose.center-p).length for r,p in zip(rows,targets))
        if change>.00001:
            ph.apply_jump(ctx,rig,cfg,dict(change=change,arc=targets,
                                         source=[r.pose.center for r in rows]))
            work=ad.action
            temps.append(work)
            rows=measure(ctx,rig)
        verify(before,rows,spans,locks,targets)
        shifts=compensation(s,rows,spans,opt)
        rotation=carry=0.
        mismatch=transition(rows,spans,fps)
        gain=0.
        final=rows
        if max(v.length for v in shifts)>.00001:
            _,path,curves=validate(rig,rig.pose.bones[COG],cfg.start,cfg.end)
            if len(curves)!=3:
                raise ValueError('Key all three COG location channels')
            scales=(1.,.5,.25,.125) if spans and opt.carry else (1.,)
            attempts=[(1.,k) for k in scales]+[(k,1.) for k in (.5,.25,.125)]
            for factor,scale in attempts:
                shifts=compensation(s,rows,spans,opt,scale)
                trial=work.copy()
                temps.append(trial)
                trial.use_fake_user=False
                ad.action=trial
                ad.action_slot=next(t for t in trial.slots if t.identifier==slot.identifier)
                bake(rig,path,curves,{cfg.start+i:r.location+factor*shifts[i] for i,r in enumerate(rows)})
                angle=lean(ctx,rig,rows,shifts,opt.rotation*factor) if spans or fitted else 0.
                candidate=measure(ctx,rig)
                if spans and (dyn.score(candidate)>dyn.score(before)+1e-5 or dyn.outside(candidate)>dyn.outside(before)):
                    continue
                if opt.terrain and any(not r.knees_ok for r in candidate):
                    continue
                if not dyn.safe(rows,candidate):
                    continue
                if transition(candidate,spans,fps)>mismatch+.0001:
                    continue
                if not spans and (dyn.score(candidate)>=dyn.score(rows)-1e-6 or dyn.outside(candidate)>dyn.outside(rows)):
                    continue
                try:
                    verify(before,candidate,spans,locks,targets)
                except ValueError:
                    continue
                rotation=angle
                carry=opt.carry*factor*scale if spans else 0.
                gain=factor
                final=candidate
                work=trial
                break
        if not fitted and not gain and change<=.00001 and slip_error(final,locks)>=drift-.00001:
            raise ValueError('No verified improvement. Check the range, contacts and limits')
        if spans and (dyn.score(final)>dyn.score(before)+1e-5 or dyn.outside(final)>dyn.outside(before)):
            raise ValueError('Flight would worsen balance. Adjust takeoff or landing keys')
        ad.action=work
        ad.action_slot=next(t for t in work.slots if t.identifier==slot.identifier)
        work.name=original.name+' | Auto Physics'
        work.use_fake_user=False
        result=work
        return dict(draft=draft,terrain=fitted,rotation=rotation,carry=carry,
                    quality=(checks(draft,targets,locks,before,spans),checks(final,targets,locks,before,spans)),source=original,action=result,slot=slot.identifier,flights=spans,locks=locks,
                    before=before,after=final,drift=drift,residual=slip_error(final,locks),
                    correction=change,impact=mismatch,settled=transition(final,spans,fps),gain=gain)
    finally:
        if result is None:
            ad.action=original
            ad.action_slot=slot
        for obj in temps:
            if obj!=result:
                bpy.data.actions.remove(obj)
        s.frame_set(time,subframe=sub)


class MT_TrajectorySample(bpy.types.PropertyGroup):
    before: FloatVectorProperty(size=3)
    after: FloatVectorProperty(size=3)
    boundary: BoolProperty()
    status: StringProperty()


class MT_Advanced(bpy.types.PropertyGroup):
    paths: CollectionProperty(type=MT_TrajectorySample)
    terrain: BoolProperty(name='Fit flat action to terrain',default=False)
    rotation: FloatProperty(name='Spine counter-lean',default=.45,min=0,max=1,subtype='FACTOR')
    first: IntProperty()
    flight: BoolProperty(name='Fit all complete flights',default=True)
    minimum: IntProperty(name='Min airborne frames',min=2,max=60,default=3)
    plants: BoolProperty(name='Lock flat feet',default=True)
    slip: FloatProperty(name='Max slip',default=.045,min=.001,max=.3,subtype='DISTANCE')
    speed: FloatProperty(name='Plant speed (BU/s)',default=.45,min=.001,max=3.)
    balance: BoolProperty(name='Transfer weight',default=True)
    carry: FloatProperty(name='Velocity carry',subtype='FACTOR',default=.24,min=0,max=1)
    absorb: FloatProperty(name='Landing compression',subtype='FACTOR',default=.65,min=0,max=1)
    window: IntProperty(name='Response frames',min=2,max=24,default=6)
    max_pulse: FloatProperty(name='Response limit',default=.075,min=0,max=.25,subtype='DISTANCE')
    source: PointerProperty(type=bpy.types.Action)
    trial: PointerProperty(type=bpy.types.Action)
    slot: StringProperty()
    summary: StringProperty()
    events: StringProperty()
    show_before: BoolProperty()


def preview(ctx,rig):
    opt=rig.mt_advanced
    s=ctx.scene
    cfg=s.mt_physics
    result=generate(ctx,rig)
    opt.source=result['source']
    opt.trial=result['action']
    opt.slot=result['slot']
    opt.show_before=cfg.show
    cfg.show=True
    spans=result['flights']
    before,after=result['before'],result['after']
    opt.events=','.join(f'{i+cfg.start}:{j+cfg.start}' for i,j in spans)
    opt.first=cfg.start
    fit=result['terrain']
    opt.summary='\n'.join([
        f"Frames passing   {result['quality'][0]:.0%} → {result['quality'][1]:.0%}",
        f"Spine   {result['rotation']:.2f}°   ·   Carry   {result['carry']:.1%}",
        *([f"Terrain   {fit[0]} foot samples", "Balance baseline   fitted feet"] if fit else []),
        f"{len(spans)} flights" + ("" if fit else f"   ·   {len(result['locks'])} plants"),
        f"Peak flight shift   {result['correction']:.3f} BU",
        *([] if fit else [f"Slip   {result['drift']:.5f} → {result['residual']:.5f} BU"]),
        f"Velocity gap   {result['impact']:.2f} → {result['settled']:.2f} BU/s",
        f"Outside support   {dyn.outside(before)} → {dyn.outside(after)}",
        f"Balance excess   {dyn.score(before):.3f} → {dyn.score(after):.3f} BU",
        f"Body response   {result['gain']:.0%}"])
    opt.paths.clear()
    edges={i for pair in spans for i in pair}
    for i,(a,b) in enumerate(zip(before,after)):
        sample=opt.paths.add()
        sample.before=result['draft'][i].pose.center
        sample.status=f"{b.pose.feet or 'Air'}   " + (f"Margin {b.margin:+.3f} BU" if b.margin is not None else b.pose.state)
        sample.after=b.pose.center
        sample.boundary=i in edges
    return result


def finish(ctx,rig,keep):
    opt=rig.mt_advanced
    ad=rig.animation_data
    trial,source=opt.trial,opt.source
    if not trial or not source:
        raise ValueError('Preview the range first')
    if keep:
        if not ad or ad.action not in (source,trial):
            raise ValueError('Select the preview action first')
        ad.action=trial
        ad.action_slot=next(sl for sl in trial.slots if sl.identifier==opt.slot)
        source.use_fake_user=True
        trial.use_fake_user=True
    elif ad and ad.action==trial:
        ad.action=source
        ad.action_slot=next(sl for sl in source.slots if sl.identifier==opt.slot)
    opt.trial=None
    opt.source=None
    opt.paths.clear()
    opt.summary=opt.events=''
    rig.mt_gait.landings=''
    ctx.scene.mt_physics.show=opt.show_before
    if not keep and not trial.users:
        bpy.data.actions.remove(trial)
    ctx.view_layer.update()


class MT_OT_advanced(bpy.types.Operator):
    bl_idname='motion_tools.advanced'
    bl_label='Advanced Auto Physics'
    bl_options={'UNDO'}
    mode: EnumProperty(items=[(v,v.title(),'') for v in ('PREVIEW','KEEP','CANCEL','COMPARE')])

    @classmethod
    def poll(cls,ctx):
        return ph.supported(rig_for(ctx))

    def execute(self,ctx):
        rig=rig_for(ctx)
        try:
            if self.mode=='PREVIEW':
                if rig.mt_advanced.trial or rig.mt_between.trial:
                    raise ValueError('Finish the active preview first')
                preview(ctx,rig)
                self.report({'INFO'},rig.mt_advanced.summary.splitlines()[0])
            elif self.mode=='COMPARE':
                opt=rig.mt_advanced
                ad=rig.animation_data
                if not opt.trial or not opt.source or ad.action not in (opt.source,opt.trial):
                    raise ValueError('Choose an active preview')
                ad.action=opt.source if ad.action==opt.trial else opt.trial
                ad.action_slot=next(sl for sl in ad.action.slots if sl.identifier==opt.slot)
                ctx.view_layer.update()
            else:
                finish(ctx,rig,self.mode=='KEEP')
        except (ValueError,RuntimeError,KeyError,StopIteration) as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}
        ph.redraw(ctx)
        return {'FINISHED'}


class MT_PT_advanced(bpy.types.Panel):
    bl_label='Advanced Auto Physics'
    bl_idname='MT_PT_advanced'
    bl_space_type='VIEW_3D'
    bl_region_type='UI'
    bl_category='Motion Tools'
    bl_order=-12

    @classmethod
    def poll(cls,ctx):
        return MT_OT_advanced.poll(ctx) and not rig_for(ctx).mt_gait.landings

    def draw(self,ctx):
        opt=rig_for(ctx).mt_advanced
        cfg=ctx.scene.mt_physics
        ui=self.layout
        if opt.trial:
            row=ui.row(align=True)
            row.operator('motion_tools.advanced',text='Keep Correction').mode='KEEP'
            row.operator('motion_tools.advanced',text='Discard').mode='CANCEL'
            box=ui.box()
            for line in opt.summary.splitlines():
                box.label(text=line)
            show=rig_for(ctx).animation_data.action==opt.trial
            ui.operator('motion_tools.advanced',text='Show Draft' if show else 'Show Correction').mode='COMPARE'
            index=ctx.scene.frame_current-opt.first
            if show and 0<=index<len(opt.paths):
                ui.label(text=opt.paths[index].status)
            ui.label(text='Cyan source   /   Gold correction')
            if opt.events:
                for span in opt.events.split(',')[:6]:
                    start,end=map(int,span.split(':'))
                    row=ui.row(align=True)
                    row.operator('motion_tools.support_frame',text=f'Takeoff {start}').frame=start
                    row.operator('motion_tools.support_frame',text=f'Land {end}').frame=end
            return
        row=ui.row(align=True)
        row.prop(cfg,'start')
        row.prop(cfg,'end')
        row.operator('motion_tools.physics',text='Timeline').mode='RANGE'
        ui.prop(cfg,'floor')
        ui.prop(opt,'flight')
        if opt.flight:
            for key in ('minimum','carry','absorb','window','max_pulse'):
                ui.prop(opt,key)
        ui.prop(opt,'terrain')
        if opt.terrain:
            ui.prop(ctx.scene.mt_terrain,'mesh')
            ui.prop(ctx.scene.mt_terrain,'distance')
            ui.prop(opt,'speed')
        else:
            ui.prop(opt,'plants')
            if opt.plants:
                ui.prop(opt,'slip')
                ui.prop(opt,'speed')
        if opt.terrain or opt.flight:
            ui.prop(opt,'rotation')
        ui.prop(opt,'balance')
        ui.operator('motion_tools.advanced',text='Preview Range Correction').mode='PREVIEW'


classes=(MT_TrajectorySample,MT_Advanced,MT_OT_advanced,MT_PT_advanced)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.Object.mt_advanced=PointerProperty(type=MT_Advanced)


def unregister():
    del bpy.types.Object.mt_advanced
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
