"""Single-frame reach assistance for the Zero Point control hierarchy."""
from math import radians
import bpy
from bpy.props import IntProperty, BoolProperty, FloatProperty, FloatVectorProperty
from mathutils import Matrix, Quaternion, Vector
from .ghost import is_zero, has_preview
from .learned import Assist,backend
from . import body as body_model
from .proposals import Reach, ORDER, suggest

LIMBS = {
    f'CTRL_{kind}_ik_{side}': (upper+'_'+side, lower+'_'+side)
    for kind,upper,lower in [('arm','upperarm','lowerarm'),('leg','thigh','calf')]
    for side in 'lr'
}
COG='CTRL_COG'
SPINE='spine_01'
NAMES={COG:'Body', 'CTRL_arm_ik_l':'Left hand','CTRL_arm_ik_r':'Right hand',
       'CTRL_leg_ik_l':'Left foot','CTRL_leg_ik_r':'Right foot'}


def limited(v, length):
    return v.normalized()*length if v.length>length else v.copy()


class Solve:
    """Every preview starts from the same evaluated pose, avoiding cumulative drift."""

    def __init__(self,ctx,provider=None):
        self.provider=provider
        self.proposal_status='geometric'
        rig=ctx.object
        pb=rig.pose.bones
        name=ctx.active_pose_bone.name
        if name not in NAMES:
            raise ValueError('Choose a hand, foot or COG control')
        if ctx.scene.frame_subframe:
            raise ValueError('Choose a whole frame')
        anim=rig.animation_data
        if not anim or not anim.action or not anim.action_slot:
            raise ValueError('Choose a keyed action first')
        if (anim.use_tweak_mode or any(not t.mute for t in anim.nla_tracks)
            or anim.action_blend_type!='REPLACE' or anim.action_influence!=1
            or len(anim.action.layers)!=1 or len(anim.action.layers[0].strips)!=1):
            raise ValueError('Use a single full-strength action without active NLA tracks')
        if not rig.is_editable or anim.action.library:
            raise ValueError('Choose an editable local rig and action')
        for key,(upper,lower) in LIMBS.items():
            if not all(n in pb for n in (key,upper,lower,SPINE,COG)):
                raise ValueError('Incomplete Zero Point rig')
            if not any(c.type=='IK' and c.subtarget==key and c.target==rig and
                       not c.mute and c.influence>.999 for c in pb[lower].constraints):
                raise ValueError('Set both arm and leg IK pairs to 1 before posing')
            if any(not c.mute and c.influence>.0001 for c in pb[key].constraints):
                raise ValueError('Disable weapon follow and constraints on the IK controls')
        if any(any(pb[n].lock_location) for n in {name,COG}):
            raise ValueError('Unlock the target and COG location channels')
        if pb[SPINE].rotation_mode!='QUATERNION' or any(pb[SPINE].lock_rotation) or pb[SPINE].lock_rotation_w:
            raise ValueError('Use unlocked quaternion rotation for spine_01')
        self.rig,self.name,self.frame=rig,name,ctx.scene.frame_current
        self.action,self.slot=anim.action,anim.action_slot
        self.inv=rig.matrix_world.to_3x3().inverted()
        self.tips={k:pb[l].tail.copy() for k,(u,l) in LIMBS.items()}
        # A pinned target can already be out of reach. Pin the visible wrist
        # or ankle and align its control on the duplicate only.
        self.gaps={k:tip-pb[k].head for k,tip in self.tips.items()
                   if (tip-pb[k].head).length>.0001}
        if any(any(pb[n].lock_location) for n in self.gaps):
            raise ValueError('A control outside reach has a locked location')
        self.upper=Quaternion()
        self.turns=(0.,)*4
        self.poles={}
        self.upper_key='spine_03'
        if isinstance(provider,body_model.Coordinated):
            for key,(_,low) in LIMBS.items():
                pole=key.replace('_ik_','_pole_')
                if (pole not in pb or any(pb[pole].lock_location) or pb[pole].constraints or
                    not any(c.type=='IK' and c.pole_target==rig and c.pole_subtarget==pole
                            and not c.mute and c.influence>.999 for c in pb[low].constraints)):
                    raise ValueError('Coordinated reach needs four editable IK pole controls')
                self.poles[pole]=pb[pole].head.copy()
            chest=pb[self.upper_key]
            if chest.rotation_mode!='QUATERNION' or chest.lock_rotation_w or any(chest.lock_rotation):
                raise ValueError('Unlock spine_03 quaternion rotation')
            self.chest=chest.rotation_quaternion.copy()
            self.chest_axes=chest.matrix.to_quaternion()
            self.chest_pivot=chest.head.copy()
            self.bends={k:pb[u].vector.angle(pb[l].vector) for k,(u,l) in LIMBS.items()}
        self.base={n:pb[n].location.copy() for n in {name,COG,*self.gaps,*self.poles}}
        self.move={}
        for n in self.base:
            b=pb[n]
            def local(offset):
                mat=b.matrix.copy()
                mat.translation+=offset
                return rig.convert_space(pose_bone=b,matrix=mat,from_space='POSE',to_space='LOCAL').translation
            origin=local(Vector())
            self.move[n]=Matrix([local(Vector(row))-origin for row in Matrix.Identity(3)]).transposed()
        self.rotation=pb[SPINE].rotation_quaternion.copy()
        self.axes=pb[SPINE].matrix.to_quaternion()
        self.pivot=pb[SPINE].head.copy()
        self.joints={k:pb[u].head.copy() for k,(u,l) in LIMBS.items()}
        self.targets={k:pb[k].head+self.gaps.get(k,Vector()) for k in NAMES}
        self.reach={k:pb[u].length+pb[l].length for k,(u,l) in LIMBS.items()}
        self.properties=[(n,'location') for n in sorted(self.base)]+[(SPINE,'rotation_quaternion')]
        if self.poles:
            self.properties.append((self.upper_key,'rotation_quaternion'))
        bag=self.action.layers[0].strips[0].channelbag(self.slot)
        paths={pb[n].path_from_id(prop) for n,prop in self.properties}
        if (any(fc.data_path in paths for fc in anim.drivers) or
            (bag and any(fc.data_path in paths and (fc.lock or fc.mute or fc.modifiers or fc.sampled_points)
                         for fc in bag.fcurves))):
            raise ValueError('Use editable control curves without drivers or modifiers')

    @classmethod
    def configured(cls,ctx):
        cfg=ctx.scene.mt_pose
        hand=ctx.active_pose_bone.name in ORDER[:2]
        if hand and cfg.recorded and cfg.strength:
            from .recorded import RecordedReach
            return cls(ctx,RecordedReach(cfg.strength))
        if hand and cfg.learned and cfg.strength:
            if cfg.coordinated:
                return cls(ctx,body_model.Coordinated(cfg.strength,cfg.learned_knees))
            return cls(ctx,Assist(cfg.strength,cfg.expanded))
        return cls(ctx)

    def status(self):
        if self.proposal_status.startswith('fallback'):
            return 'Geometry (fallback)'
        if self.proposal_status=='suggested':
            if getattr(self.provider,'label','')=='CMU reach':
                return 'CMU reach'
            return 'Learned · '+getattr(self.provider,'label','local')
        return 'Geometry'

    def restore(self,ctx):
        pb=self.rig.pose.bones
        for n,v in self.base.items():
            pb[n].location=v
        pb[SPINE].rotation_quaternion=self.rotation
        if self.poles:
            pb[self.upper_key].rotation_quaternion=self.chest
        ctx.view_layer.update()

    def solve(self,offset,follow,lean):
        self.proposal_status='geometric'
        if isinstance(self.provider,Assist) and offset.length>=.32:
            self.proposal_status='fallback: drag exceeds training range'
            return self.constrain(offset,follow,lean)
        if self.provider is not None and self.name in ORDER[:2] and offset.length>1e-8:
            request=Reach(ORDER.index(self.name),tuple(offset),
                          tuple(tuple(self.joints[k]-self.pivot) for k in ORDER),
                          tuple(tuple(self.targets[k]-self.pivot) for k in ORDER),
                          tuple(self.reach[k] for k in ORDER),follow,lean)
            try:
                shift=Vector(suggest(self.provider,request))
                if isinstance(self.provider,Assist) and offset.length>.24:
                    t=(offset.length-.24)/.08
                    shift=shift.lerp(limited(offset*follow,.24),t*t*(3-2*t))
                result=self.constrain(offset,follow,lean,shift)
                self.proposal_status='suggested'
                return result
            except Exception as exc:
                self.proposal_status='fallback: '+str(exc)
        return self.constrain(offset,follow,lean)

    def constrain(self,offset,follow,lean,proposal=None):
        self.upper=Quaternion()
        self.turns=(0.,)*4
        if offset.length<1e-8:
            return Vector(),Quaternion()
        body=self.name==COG
        hand=self.name.startswith('CTRL_arm')
        shift=offset.copy() if body else limited(offset*follow,.24)
        if proposal is not None:
            shift=proposal
        twist=Quaternion()
        if hand and lean:
            arm=self.joints[self.name]-self.pivot
            angular=limited(arm.cross(offset-shift)*(lean/max(.001,arm.length_squared)),radians(24))
            if angular.length>1e-7:
                twist=Quaternion(angular.normalized(),angular.length)
        if proposal is not None and isinstance(self.provider,body_model.Coordinated):
            twist,self.upper,self.turns=self.provider.rotations(twist,lean,offset.length)
        # A translated shoulder or hip must stay inside the reach sphere of
        # its fixed IK goal. Use successive projections onto the four balls.
        balls=[]
        for key,joint in self.joints.items():
            goal=self.targets[key]+(offset if key==self.name else Vector())
            center=self.joint_after(key,twist)
            reach=self.reach[key]
            initial=(self.targets[key]-joint).length
            radius=max(initial,reach*.997) if key!=self.name else reach*.997
            balls.append((goal-center,radius))
        for _ in range(40):
            old=shift.copy()
            for center,radius in balls:
                shift=center+limited(shift-center,radius)
            if (shift-old).length<1e-6:
                break
        if any((shift-c).length>r+.0001 for c,r in balls) or shift.length>.45:
            raise ValueError('Beyond reach. Try a shorter move or less spine lean')
        if body and (shift-offset).length>.0003:
            raise ValueError('That body move would pull a hand or foot off its target')
        return shift,twist

    def joint_after(self,key,twist):
        joint=self.joints[key]
        if 'arm' not in key:
            return joint
        if self.poles:
            joint=self.chest_pivot+self.upper@(joint-self.chest_pivot)
        return self.pivot+twist@(joint-self.pivot)

    def preview(self,ctx,delta,follow,lean):
        offset=self.inv@Vector(delta)
        shift,twist=self.solve(offset,follow,lean)
        pb=self.rig.pose.bones
        for n,v in self.base.items():
            displacement=shift if n==COG else self.gaps.get(n,Vector())
            if n==self.name and n!=COG:
                displacement=displacement+offset
            pb[n].location=v+self.move[n]@displacement
        if self.poles:
            pb[self.upper_key].rotation_quaternion=self.chest @ self.chest_axes.inverted() @ self.upper @ self.chest_axes
            for key,angle in zip(ORDER,self.turns):
                pole=key.replace('_ik_','_pole_')
                start=self.joint_after(key,twist)+shift
                goal=self.targets[key]+(offset if key==self.name else Vector())
                axis=goal-start
                if axis.length>.001 and abs(angle)>1e-7:
                    ray=self.poles[pole]-start
                    move=Quaternion(axis.normalized(),angle)@ray-ray
                    pb[pole].location=self.base[pole]+self.move[pole]@move
        pb[SPINE].rotation_quaternion=self.rotation @ self.axes.inverted() @ twist @ self.axes
        ctx.view_layer.update()
        self.offset=offset
        try:
            self.verify()
        except ValueError as exc:
            if self.proposal_status!='suggested':
                raise
            self.restore(ctx)
            provider=self.provider
            self.provider=None
            try:
                return self.preview(ctx,delta,follow,lean)
            finally:
                self.provider=provider
                self.proposal_status='fallback: '+str(exc)
        return (self.rig.matrix_world.to_3x3()@shift).length

    def verify(self):
        pb=self.rig.pose.bones
        error=(pb[self.name].head-self.targets[self.name]-self.offset).length
        if error>.0002:
            raise ValueError('Target did not follow the requested offset')
        for k,(_,lower) in LIMBS.items():
            if self.poles and self.proposal_status=='suggested':
                bend=pb[LIMBS[k][0]].vector.angle(pb[lower].vector)
                if bend>max(radians(155),self.bends[k]+.002):
                    raise ValueError('Bend limit exceeded')
            actual=pb[lower].tail
            reference=self.targets[k]+self.offset if k==self.name else self.tips[k]
            if (actual-reference).length>.0005:
                raise ValueError(f'{NAMES[k]} missed its pin. Reduce the offset')

    def commit(self,ctx):
        rig=self.rig
        anim=rig.animation_data
        pb=rig.pose.bones
        if anim.action!=self.action or ctx.scene.frame_current!=self.frame:
            raise ValueError('Frame or action changed. Restart Auto Pose')
        values={(n,prop):getattr(pb[n],prop).copy() for n,prop in self.properties}
        copy=self.action.copy()
        try:
            copy.name=self.action.name+' | Auto Pose'
            copy.use_fake_user=False
            anim.action=copy
            anim.action_slot=next(s for s in copy.slots if s.identifier==self.slot.identifier)
            for (n,prop),value in values.items():
                old=self.base[n] if prop=='location' else (self.rotation if n==SPINE else self.chest)
                if all(abs(a-b)<1e-7 for a,b in zip(old,value)):
                    continue
                setattr(pb[n],prop,value)
                if not pb[n].keyframe_insert(data_path=prop,frame=self.frame,group=n):
                    raise ValueError('Could not key '+n)
            ctx.scene.frame_set(self.frame)
            self.verify()
            self.action.use_fake_user=True
        except Exception:
            anim.action=self.action
            anim.action_slot=self.slot
            bpy.data.actions.remove(copy)
            self.restore(ctx)
            raise
        return copy.name


class PoseSequence:
    """Keep only the latest solved copy and retain the original for Escape."""
    def __init__(self,solve):
        self.source=solve.action
        self.slot=solve.slot
        self.frame=solve.frame
        self.rig=solve.rig
        self.fake=self.source.use_fake_user
        self.pending=None

    def key(self,ctx,solve):
        solve.commit(ctx)
        previous=self.pending
        self.pending=self.rig.animation_data.action
        self.pending.name=self.source.name+' | Pose sequence'
        if previous:
            previous.use_fake_user=False
            if not previous.users:
                bpy.data.actions.remove(previous)

    def rollback(self,ctx):
        if not self.pending:
            return
        ad=self.rig.animation_data
        ad.action=self.source
        ad.action_slot=self.slot
        self.source.use_fake_user=self.fake
        if not self.pending.users:
            bpy.data.actions.remove(self.pending)
        self.pending=None
        ctx.scene.frame_set(self.frame)


class MT_PoseOptions(bpy.types.PropertyGroup):
    advance: IntProperty(name='Frames per pose',default=4,min=1,max=120)
    recorded: BoolProperty(name='Use CMU reach examples',default=False)
    learned: BoolProperty(name='Learned reach (experimental)',default=False,
                          description='Suggest body movement from Zero Point climbing clips for hand drags up to 0.32 rig units')
    coordinated: BoolProperty(name='Coordinated body',default=False,
                              description='Use learned hip, spine, shoulder and bend changes with IK pins')
    learned_knees: BoolProperty(name='Learned knee swivel',default=False,
                               description='Experimental pole offsets. Leave off to preserve knee pole placement')
    expanded: BoolProperty(name='Use expanded CMU model',default=False,
                           description='Use the model trained on retargeted CMU clips and synthetic reaches')
    strength: FloatProperty(name='Learned mix',min=0,max=1,default=.5,subtype='FACTOR',
                            description='Blend the geometric and predicted body shifts before IK')
    follow: FloatProperty(name='Body follow',min=0,max=1,default=.35,subtype='FACTOR',
                          description='Preferred share of the move for the hips, adjusted for reach')
    lean: FloatProperty(name='Spine lean',min=0,max=1,default=.65,subtype='FACTOR',
                        description='Lean toward a hand target, up to 24 degrees')


class MOTION_OT_auto_pose(bpy.types.Operator):
    bl_idname='motion_tools.auto_pose'
    bl_label='Auto Pose'
    bl_description='Preview a world offset, then key the solved pose on an action copy'
    bl_options={'UNDO'}
    delta: FloatVectorProperty(name='World offset',subtype='TRANSLATION',unit='LENGTH',size=3)
    drag: BoolProperty(default=False,options={'SKIP_SAVE'})
    _solve=None
    _sequence=None
    _warning=''
    _travel=0.

    @classmethod
    def poll(cls,ctx):
        return (ctx.mode=='POSE' and is_zero(ctx.object) and ctx.active_pose_bone is not None
                and ctx.active_pose_bone.name in NAMES and not has_preview(ctx.object))

    def check(self,ctx):
        cfg=ctx.scene.mt_pose
        try:
            self._travel=self._solve.preview(ctx,self.delta,cfg.follow,cfg.lean)
            self._warning=''
        except ValueError as exc:
            self._warning=str(exc)
            self._solve.restore(ctx)
        return True

    def invoke(self,ctx,event):
        if has_preview(ctx.object) or ctx.screen.is_animation_playing:
            self.report({'ERROR'},'Stop playback and finish previews before posing')
            return {'CANCELLED'}
        try:
            self._solve=Solve.configured(ctx)
        except ValueError as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}
        self.delta=(0,0,0)
        if not self.drag:
            return ctx.window_manager.invoke_props_dialog(self,width=390,confirm_text='Key on Copy')
        self._sequence=PoseSequence(self._solve)
        self._region=next(r for r in ctx.area.regions if r.type=='WINDOW')
        self._start=Vector((event.mouse_x,event.mouse_y))
        self._axis=None
        ctx.window_manager.modal_handler_add(self)
        ctx.area.header_text_set('Move mouse to pose  |  X Y Z constrain  |  Space to key and advance  |  Click to finish  |  Esc to cancel')
        return {'RUNNING_MODAL'}

    def draw(self,ctx):
        self.layout.label(text=f'{NAMES[self._solve.name]}    ·    Frame {self._solve.frame}')
        self.layout.prop(self,'delta')
        self.layout.label(text=self._solve.status())
        if self._solve.gaps:
            self.layout.label(text='Out-of-reach controls will align to visible joints')
        self.layout.label(text=self._warning or f'Body shift   {self._travel:.4f} BU')

    def modal(self,ctx,event):
        from bpy_extras.view3d_utils import region_2d_to_location_3d
        if event.type in {'ESC','RIGHTMOUSE'}:
            self.cancel(ctx)
            return {'CANCELLED'}
        if event.type=='SPACE' and event.value=='PRESS' and not event.is_repeat:
            if self._warning or Vector(self.delta).length<1e-6:
                self.report({'WARNING'},self._warning or 'Move the control before keying')
                return {'RUNNING_MODAL'}
            target=min(ctx.scene.frame_end,self._solve.frame+ctx.scene.mt_pose.advance)
            if target<=self._solve.frame:
                self.report({'WARNING'},'End of timeline. Click to finish')
                return {'RUNNING_MODAL'}
            try:
                self._sequence.key(ctx,self._solve)
                ctx.scene.frame_set(target)
                self._solve=Solve.configured(ctx)
                self.delta=(0,0,0)
                self._start=Vector((event.mouse_x,event.mouse_y))
                ctx.area.header_text_set(f'Frame {target}  |  Move to pose  |  Space to key and advance  |  Enter to finish  |  Esc to undo sequence')
                return {'RUNNING_MODAL'}
            except (ValueError,RuntimeError,StopIteration) as exc:
                self.cancel(ctx)
                self.report({'ERROR'},str(exc))
                return {'CANCELLED'}
        if event.type in {'LEFTMOUSE','RET','NUMPAD_ENTER'} and event.value=='PRESS':
            if self._sequence.pending and Vector(self.delta).length<1e-6:
                self._solve.restore(ctx)
                ctx.area.header_text_set(None)
                return {'FINISHED'}
            if self._warning:
                self.report({'WARNING'},self._warning)
                return {'RUNNING_MODAL'}
            ctx.area.header_text_set(None)
            return self.execute(ctx)
        if event.type in {'X','Y','Z'} and event.value=='PRESS':
            self._axis=None if self._axis==event.type else event.type
        elif event.type!='MOUSEMOVE':
            return {'RUNNING_MODAL'}
        start=self._start
        mouse=Vector((event.mouse_x,event.mouse_y))
        origin=self._solve.rig.matrix_world @ self._solve.targets[self._solve.name]
        region=self._region
        def project(p):
            return region_2d_to_location_3d(region,ctx.space_data.region_3d,
                         (p.x-region.x,p.y-region.y),origin)
        move=project(mouse)-project(start)
        if self._axis:
            axis='XYZ'.index(self._axis)
            move=Vector([move[i] if i==axis else 0. for i in range(3)])
        self.delta=move
        self.check(ctx)
        ctx.area.header_text_set(self._warning or
            f'{self._solve.status()}   {self._axis or "View"}   ·   Body shift {self._travel:.3f} BU   ·   Space to key and advance   ·   Click to finish   ·   Esc to cancel')
        ctx.area.tag_redraw()
        return {'RUNNING_MODAL'}

    def cancel(self,ctx):
        if self._solve:
            self._solve.restore(ctx)
        if self._sequence:
            self._sequence.rollback(ctx)
        if self.drag and ctx.area:
            ctx.area.header_text_set(None)

    def execute(self,ctx):
        try:
            if not self._solve:
                self._solve=Solve.configured(ctx)
            if Vector(self.delta).length<1e-6:
                raise ValueError('Choose a nonzero offset')
            self.check(ctx)
            if self._warning:
                raise ValueError(self._warning)
            if self._sequence and self._sequence.pending:
                self._sequence.key(ctx,self._solve)
                result=self._sequence.pending.name
            else:
                result=self._solve.commit(ctx)
        except (ValueError,RuntimeError) as exc:
            self.cancel(ctx)
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}
        self.report({'INFO'},'Keyed '+result+' · '+self._solve.status())
        return {'FINISHED'}


class MOTION_PT_auto_pose(bpy.types.Panel):
    bl_label='Auto Pose'
    bl_idname='MOTION_PT_auto_pose'
    bl_space_type='VIEW_3D'
    bl_region_type='UI'
    bl_category='Motion Tools'
    bl_order=-3

    @classmethod
    def poll(cls,ctx):
        return ctx.mode in {'POSE','OBJECT'} and is_zero(ctx.object)

    def draw(self,ctx):
        layout=self.layout
        cfg=ctx.scene.mt_pose
        for pair in [list(NAMES)[1:3],list(NAMES)[3:]]:
            row=layout.row(align=True)
            for n in pair:
                row.operator('motion_tools.select_control',text=NAMES[n]).target=n
        layout.operator('motion_tools.select_control',text='Body center').target=COG
        if not MOTION_OT_auto_pose.poll(ctx):
            layout.label(text='Choose a target above')
            return
        active=ctx.active_pose_bone.name
        layout.label(text=NAMES[active]+'   ·   Other limbs pinned')
        if active!=COG:
            layout.prop(cfg,'follow')
        if 'arm' in active:
            layout.prop(cfg,'lean')
            layout.prop(cfg,'recorded')
            if cfg.recorded:
                layout.prop(cfg,'strength')
            else:
                layout.prop(cfg,'learned')
            if cfg.learned and not cfg.recorded:
                layout.prop(cfg,'coordinated')
                if cfg.coordinated:
                    layout.prop(cfg,'learned_knees')
                else:
                    layout.prop(cfg,'expanded')
                layout.prop(cfg,'strength')
                layout.label(text='Geometry beyond 0.32 rig units',icon='INFO')
        layout.prop(cfg,'advance')
        layout.label(text='Space to key and advance during drag')
        layout.operator('motion_tools.auto_pose',text='Drag to Pose').drag=True
        layout.operator('motion_tools.auto_pose',text='Enter Offset').drag=False
        if any((ctx.object.pose.bones[lower].tail-ctx.object.pose.bones[k].head).length>.0001
               for k,(_,lower) in LIMBS.items() if k in ctx.object.pose.bones and lower in ctx.object.pose.bones):
            layout.label(text='Aligns out-of-reach controls',icon='INFO')
        layout.label(text='Confirm to key an action copy')


classes=(MT_PoseOptions,MOTION_OT_auto_pose,MOTION_PT_auto_pose)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.Scene.mt_pose=bpy.props.PointerProperty(type=MT_PoseOptions)


def unregister():
    body_model.model.cache_clear()
    backend.cache_clear()
    del bpy.types.Scene.mt_pose
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
