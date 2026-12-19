"""Fit Zero Point's flat-ground animation to a mesh with world-space sole rays."""
from math import cos, radians, sqrt, degrees
import bpy
from bpy.props import BoolProperty, FloatProperty, PointerProperty
from mathutils import Vector as V, Quaternion
from . import physics as ph
from .ghost import rig_for
from .posing import LIMBS, COG
from .lock import validate, location_curves

UP=V((0,0,1))
FEET=['CTRL_leg_ik_'+side for side in 'lr']


class Ground:
    def __init__(self,obj,distance):
        self.obj=obj
        self.world=obj.matrix_world.copy()
        self.inv=self.world.inverted()
        self.normal=self.inv.to_3x3().transposed()
        self.distance=distance

    def hit(self,p):
        top=p+UP*self.distance
        ok,q,n,_=self.obj.ray_cast(self.inv@top,self.inv.to_3x3()@(-UP))
        z=(self.world@q).z
        if not ok or abs(z-p.z)>self.distance:
            raise ValueError('No terrain under sole. Check mesh coverage and ray range')
        n=(self.normal@n).normalized()
        if n.z<0:
            n=-n
        if n.z<.707:
            raise ValueError('Terrain exceeds 45 degrees')
        return z,n


def height_shift(rig,targets,wanted,opt):
    # Intersect vertical translation intervals for the four pinned endpoints.
    lo,hi=-opt.limit,opt.limit
    world=rig.matrix_world
    pb=rig.pose.bones
    for key,(upper,lower) in LIMBS.items():
        a,b=pb[upper],pb[lower]
        if not any(c.type=='IK' and not c.mute and c.subtarget==key and c.target in (rig,rig.original)
                   and c.influence>.999 for c in b.constraints):
            raise ValueError('Enable full IK for both arms and legs')
        goal=targets[key]
        delta=goal-world@a.head
        u=(world@a.tail-world@a.head).length
        v=(world@b.tail-world@b.head).length
        angle=opt.min_bend if key in FEET else 2
        square=u*u+v*v+2*u*v*cos(radians(angle))-delta.xy.length_squared
        if square<0:
            raise ValueError('Horizontal target exceeds limb reach')
        radius=sqrt(square)
        lo=max(lo,delta.z-radius)
        hi=min(hi,delta.z+radius)
        if key in FEET:
            lower_sq=u*u+v*v+2*u*v*cos(radians(opt.max_bend))-delta.xy.length_squared
            if lower_sq>0:
                lo=max(lo,delta.z+sqrt(lower_sq))
    if lo>hi:
        raise ValueError('No shared pelvis height within limb and shift limits')
    return min(hi,max(lo,wanted))


def sample(ctx,rig,opt,cfg,plant_speed=None):
    scene=ctx.scene
    anchors={}
    previous={}
    rows=[]
    for f in range(cfg.start,cfg.end+1):
        scene.frame_set(f)
        deps=ctx.evaluated_depsgraph_get()
        ground=Ground(opt.mesh.evaluated_get(deps),opt.distance)
        ev=rig.evaluated_get(deps)
        pb=ev.pose.bones
        world=ev.matrix_world
        soles=list(ph.soles(ev,cfg))
        goals={key:world@pb[lower].tail for key,(_,lower) in LIMBS.items()}
        values={}
        lifts={}
        contacts=[]
        for key in FEET:
            foot=pb[key]
            mat=world@foot.matrix
            source=mat.translation.copy()
            if (source-goals[key]).length>.0005:
                raise ValueError(f'Unreachable source ankle at {f}')
            points=[p for side,p in soles if side==key[-1]]
            gap=min(p.z for p in points)-cfg.floor
            planted=gap<=opt.band
            if planted:
                anchor=anchors.setdefault(key,source.copy())
                speed=(source.xy-previous.get(key,source).xy).length*scene.render.fps/scene.render.fps_base
                previous[key]=source
                if (anchor.xy-source.xy).length>opt.drift or (plant_speed is not None and speed>plant_speed):
                    anchor=anchors[key]=source.copy()
                contacts.append(key)
            else:
                previous.pop(key,None)
                anchors.pop(key,None)
                anchor=source
            center=sum(points,V())/len(points)
            slide=anchor-source
            slide.z=0
            _,normal=ground.hit(center+slide)
            # Fade slope alignment out during swing, keep authored foot roll.
            weight=max(0.,min(1.,1-(gap-opt.band)/.08))
            tilt=Quaternion().slerp(UP.rotation_difference(normal),weight) if opt.align else Quaternion()
            moved=[source+slide+tilt@(p-source) for p in points]
            dz=max(ground.hit(p)[0]-p.z for p in moved)+max(0.,gap if not planted else 0.)
            if abs(dz)>opt.distance:
                raise ValueError(f'Foot correction exceeds ray range at {f}')
            lifts[key]=(dz,max(0.,gap) if not planted else 0.)
            goal=source+slide+UP*dz
            goals[key]=goal
            target=tilt.to_matrix().to_4x4()@mat
            target.translation=goal
            local=ev.convert_space(pose_bone=foot,matrix=target,from_space='WORLD',to_space='LOCAL')
            rot=local.to_quaternion()
            rot.make_compatible(rows[-1][0][key][1] if rows else foot.rotation_quaternion)
            values[key]=(local.translation.copy(),rot)
        rows.append((values,goals,contacts,lifts))

    # Interpolate tread heights during swing so the leading toe crossing a
    # riser does not snap the entire limb up by one step. Never cross the mesh.
    adjusted=[{k:v[0] for k,v in row[3].items()} for row in rows]
    for key in FEET:
        stance=[j for j,row in enumerate(rows) if key in row[2]]
        for left,right in zip(stance,stance[1:]):
            for j in range(left+1,right):
                t=(j-left)/(right-left)
                t=t*t*(3-2*t)
                dz,gap=rows[j][3][key]
                rise=adjusted[left][key]*(1-t)+adjusted[right][key]*t
                adjusted[j][key]=max(dz-gap+min(gap,.006),rise)
    wanted=[sum(pair.values())*.5*opt.follow for pair in adjusted]
    for j,(values,goals,contacts,lifts) in enumerate(rows):
        scene.frame_set(cfg.start+j)
        ev=rig.evaluated_get(ctx.evaluated_depsgraph_get())
        pb=ev.pose.bones
        world=ev.matrix_world
        for key in FEET:
            goals[key].z+=adjusted[j][key]-lifts[key][0]
            foot=pb[key]
            mat=world@foot.matrix
            mat.translation=goals[key]
            local=ev.convert_space(pose_bone=foot,matrix=mat,from_space='WORLD',to_space='LOCAL')
            values[key]=(local.translation.copy(),values[key][1])
        mean=sum(w*wanted[min(len(rows)-1,max(0,j+i))]
                 for i,w in enumerate((1,2,3,2,1),-2))/9
        shift=height_shift(ev,goals,mean,opt)
        cog=pb[COG]
        mat=world@cog.matrix
        mat.translation+=UP*shift
        local=ev.convert_space(pose_bone=cog,matrix=mat,from_space='WORLD',to_space='LOCAL')
        values[COG]=(local.translation.copy(),)
        rows[j]=(values,goals,contacts,shift)
    return rows


def check(ctx,rig,opt,cfg,rows):
    peak=0.
    plants=0
    for f,(_,goals,contacts,shift) in enumerate(rows,cfg.start):
        ctx.scene.frame_set(f)
        deps=ctx.evaluated_depsgraph_get()
        ev=rig.evaluated_get(deps)
        ground=Ground(opt.mesh.evaluated_get(deps),opt.distance)
        world=ev.matrix_world
        pb=ev.pose.bones
        for key,(upper,lower) in LIMBS.items():
            err=(world@pb[lower].tail-goals[key]).length
            peak=max(peak,err)
            if err>.0005:
                raise ValueError(f'{key} missed by {err:.5f} BU at {f}')
            if key in FEET:
                bend=degrees(pb[upper].vector.angle(pb[lower].vector))
                if not opt.min_bend-.2<=bend<=opt.max_bend+.2:
                    raise ValueError(f'Knee bend {bend:.1f} outside limits at {f}')
        soles=list(ph.soles(ev,cfg))
        for key in FEET:
            gap=min(p.z-ground.hit(p)[0] for side,p in soles if side==key[-1])
            if gap<-.0006 or (key in contacts and gap>.0006):
                raise ValueError(f'Sole check failed on {key} at {f} ({gap:.5f} BU)')
        plants+=len(contacts)
    return plants,peak,max(abs(row[3]) for row in rows)


def solve(ctx,rig,keep,*,plant_speed=None,preview=False):
    scene=ctx.scene
    cfg,opt=scene.mt_physics,scene.mt_terrain
    if not opt.mesh or opt.mesh.find_armature()==rig:
        raise ValueError('Choose a separate terrain mesh')
    if not 2<=cfg.end-cfg.start<=600:
        raise ValueError('Use 3–601 frames')
    ad=rig.animation_data
    channels=[]
    for key in [COG,*FEET]:
        bone=rig.pose.bones[key]
        validate(rig,bone,cfg.start,cfg.end)
        if key in FEET and (bone.rotation_mode!='QUATERNION' or any(bone.lock_rotation) or bone.lock_rotation_w):
            raise ValueError('Use unlocked quaternion foot controls')
        for i,prop in enumerate(['location','rotation_quaternion'] if key in FEET else ['location']):
            path=bone.path_from_id(prop)
            curves=location_curves(ad.action,ad.action_slot,path)
            if any(fc.data_path==path for fc in ad.drivers) or any(
                    fc.lock or fc.mute or fc.modifiers or fc.sampled_points or
                    fc.extrapolation!='CONSTANT' or not fc.keyframe_points or
                    any(not float(k.co.x).is_integer() for k in fc.keyframe_points)
                    for fc in curves.values()):
                raise ValueError('Use editable whole-frame keys without modifiers or drivers')
            channels.append((key,i,path,curves,tuple(getattr(bone,prop))))
    old,slot=ad.action,ad.action_slot
    frame,sub=scene.frame_current,scene.frame_subframe
    trial=None
    accepted=False
    try:
        rows=sample(ctx,rig,opt,cfg,plant_speed)
        trial=old.copy()
        trial.name=old.name+' | Terrain'
        trial.use_fake_user=False
        ad.action=trial
        ad.action_slot=next(s for s in trial.slots if s.identifier==slot.identifier)
        for key,i,path,curves,default in channels:
            for axis,base in enumerate(default):
                fc=trial.fcurve_ensure_for_datablock(rig,path,index=axis)
                source=curves.get(axis)
                # Keep outside keys and guard both edges of the bake.
                for k in reversed(list(fc.keyframe_points)):
                    if cfg.start-1<=k.co.x<=cfg.end+1:
                        fc.keyframe_points.remove(k,fast=True)
                for f in range(cfg.start-1,cfg.end+2):
                    if cfg.start<=f<=cfg.end:
                        value=rows[f-cfg.start][0][key][i][axis]
                    else:
                        value=source.evaluate(f) if source else base
                    k=fc.keyframe_points.insert(f,value,options={'FAST'})
                    k.interpolation='LINEAR'
                fc.update()
        trial.update_tag()
        rig.update_tag()
        result=check(ctx,rig,opt,cfg,rows)
        if keep:
            if not preview:
                old.use_fake_user=True
            accepted=True
        return result
    finally:
        if trial and not accepted:
            ad.action=old
            ad.action_slot=slot
            bpy.data.actions.remove(trial)
        scene.frame_set(frame,subframe=sub)


class Settings(bpy.types.PropertyGroup):
    mesh: PointerProperty(name='Terrain',type=bpy.types.Object,poll=lambda self,o:o.type=='MESH')
    distance: FloatProperty(name='Ray range',default=.6,min=.01,max=10,subtype='DISTANCE')
    band: FloatProperty(name='Plant height',default=.018,min=0,max=.15,subtype='DISTANCE')
    drift: FloatProperty(name='Plant lock radius',default=.035,min=0,max=.25,subtype='DISTANCE')
    align: BoolProperty(name='Align to slope',default=True)
    follow: FloatProperty(name='Body follow',default=.85,subtype='FACTOR',min=0,max=1)
    limit: FloatProperty(name='Pelvis limit',default=.32,min=.001,max=1,subtype='DISTANCE')
    min_bend: FloatProperty(name='Min knee °',default=6,min=0,max=80)
    max_bend: FloatProperty(name='Max knee °',default=145,min=85,max=170)


class MT_OT_terrain(bpy.types.Operator):
    bl_idname='motion_tools.terrain'
    bl_label='Fit to Terrain'
    bl_options={'UNDO'}
    apply: BoolProperty(default=False)

    def execute(self,ctx):
        rig=rig_for(ctx)
        if not ph.supported(rig):
            return {'CANCELLED'}
        try:
            count,err,height=solve(ctx,rig,self.apply)
        except (RuntimeError,ValueError,KeyError) as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}
        msg='Applied' if self.apply else 'Verified'
        self.report({'INFO'},f'{msg} · {count} planted foot samples · {height:.3f} BU pelvis shift · {err:.6f} BU peak target error')
        return {'FINISHED'}


class MT_PT_terrain(bpy.types.Panel):
    bl_label='Terrain and Foot Placement'
    bl_order=-10
    bl_idname='MT_PT_terrain'
    bl_space_type='VIEW_3D'
    bl_region_type='UI'
    bl_category='Motion Tools'

    @classmethod
    def poll(cls,ctx):
        return ph.supported(rig_for(ctx))

    def draw(self,ctx):
        ui=self.layout
        cfg=ctx.scene.mt_physics
        opt=ctx.scene.mt_terrain
        ui.prop(opt,'mesh')
        row=ui.row(align=True)
        row.prop(cfg,'start')
        row.prop(cfg,'end')
        ui.prop(cfg,'floor',text='Source floor')
        for name in ('distance','band','drift','align','follow','limit'):
            ui.prop(opt,name)
        row=ui.row(align=True)
        row.prop(opt,'min_bend')
        row.prop(opt,'max_bend')
        ui.operator('motion_tools.terrain',text='Check Terrain Fit').apply=False
        ui.operator('motion_tools.terrain',text='Fit on Action Copy').apply=True


classes=(Settings,MT_OT_terrain,MT_PT_terrain)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.Scene.mt_terrain=PointerProperty(type=Settings)


def unregister():
    del bpy.types.Scene.mt_terrain
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
