"""Live onion skins from evaluated meshes. No objects or actions are created."""
import bpy
import numpy as np
from bpy.props import BoolProperty, EnumProperty, FloatProperty, IntProperty, StringProperty
from bpy.app.handlers import persistent

_cache = {}
_handles = []
MAX_VERTICES = 2200000
MAX_TRIANGLES = 4500000


def rig_for(ctx):
    obj = ctx.object
    if obj and obj.type == 'ARMATURE':
        return obj
    if obj and obj.type == 'MESH':
        return obj.find_armature()


def is_zero(rig):
    return rig and rig.type=='ARMATURE' and all(n in rig.pose.bones for n in
                       ('CTRL_COG','CTRL_pelvis','CTRL_arm_ik_l','CTRL_leg_ik_r','CTRL_weapon'))


def has_preview(rig):
    return bool(rig.mt_advanced.trial or rig.mt_between.trial or rig.mt_multi.trial)


def action_keys(rig):
    ad = rig.animation_data
    frames = set()
    if ad and ad.action and ad.action_slot:
        for layer in ad.action.layers:
            for strip in layer.strips:
                bag = strip.channelbag(ad.action_slot)
                if bag:
                    for curve in bag.fcurves:
                        if not curve.mute:
                            frames.update(int(k.co.x) for k in curve.keyframe_points
                                          if k.co.x.is_integer())
    return frames


def bounds(scene):
    if scene.use_preview_range:
        return scene.frame_preview_start, scene.frame_preview_end
    return scene.frame_start, scene.frame_end


def pick(data,cfg,frame):
    available=data['frames']
    if cfg.mode=='KEYS':
        available=data['keys']
    if cfg.mode=='FIXED':
        return [f for f in sorted({cfg.first,cfg.second}) if f in available and f!=frame]
    if cfg.mode=='STEP':
        available=[f for f in available if (f-frame)%cfg.step==0]
    before=[f for f in available if f<frame][-cfg.count:] if cfg.past else []
    after=[f for f in available if f>frame][:cfg.count] if cfg.future else []
    return before+after[::-1]


def snapshot(ob,deps):
    evaluated=ob.evaluated_get(deps)
    mesh=evaluated.data
    coords=np.empty((len(mesh.vertices),3),dtype='f')
    mesh.vertices.foreach_get('co',coords.ravel())
    mat=np.array(evaluated.matrix_world,dtype='f')
    world=coords@mat[:3,:3].T+mat[:3,3]
    mesh.calc_loop_triangles()
    tris=np.empty((len(mesh.loop_triangles),3),dtype=np.int32)
    mesh.loop_triangles.foreach_get('vertices',tris.ravel())
    return world,tris


def capture(ctx,rig):
    scene=ctx.scene
    a,b=bounds(scene)
    meshes=[o for o in ctx.visible_objects if o.type=='MESH' and o.find_armature()==rig]
    if not meshes:
        raise ValueError("Show at least one mesh bound to this armature")
    if b<=a or b-a>=250:
        raise ValueError("Set a preview range of 2–250 frames")
    current,sub=scene.frame_current,scene.frame_subframe
    samples={}
    vertices=triangles=0
    try:
        for f in range(a,b+1):
            scene.frame_set(f)
            deps=ctx.evaluated_depsgraph_get()
            parts=[]
            for ob in meshes:
                v,t=snapshot(ob,deps)
                vertices+=len(v)
                triangles+=len(t)
                if vertices>MAX_VERTICES or triangles>MAX_TRIANGLES:
                    raise ValueError("Ghost cache too large. Shorten the preview range")
                if len(t):
                    parts.append((v,t))
            samples[f]=parts
    finally:
        scene.frame_set(current,subframe=sub)
    ad=rig.animation_data
    data=dict(uid=rig.session_uid,frames=samples,keys=sorted(action_keys(rig)&samples.keys()),
              batches={},names=[o.name for o in meshes],
              action=ad.action.session_uid if ad and ad.action else None)
    _cache[scene.session_uid]=data
    scene.mt_ghost.visible=True
    return data


def active(ctx):
    rig=rig_for(ctx)
    data=_cache.get(ctx.scene.session_uid)
    if rig and data and data['uid']==rig.session_uid:
        ad=rig.animation_data
        if data['action']==(ad.action.session_uid if ad and ad.action else None):
            return data


def draw():
    ctx=bpy.context
    cfg=ctx.scene.mt_ghost
    if not cfg.visible or not ctx.space_data.overlay.show_overlays:
        return
    data=active(ctx)
    if not data:
        return
    import gpu
    from mathutils import Vector
    from gpu_extras.batch import batch_for_shader
    now=ctx.scene.frame_current
    frames=pick(data,cfg,now)
    shader=gpu.shader.from_builtin('UNIFORM_COLOR')
    batches=data['batches']
    for key in list(batches):
        if key not in frames:
            del batches[key]
    depth=gpu.state.depth_test_get()
    blend=gpu.state.blend_get()
    try:
        gpu.state.blend_set('ALPHA')
        gpu.state.depth_test_set('NONE' if cfg.xray else 'LESS_EQUAL')
        gpu.state.face_culling_set('BACK')
        for f in frames:
            if f not in batches:
                batches[f]=[batch_for_shader(shader,'TRIS',{'pos':verts},indices=tris)
                            for verts,tris in data['frames'][f]]
            color=(.05,.77,1.) if f<now else (1.,.31,.045)
            shader.bind()
            shader.uniform_float('color',(*color,cfg.opacity))
            with gpu.matrix.push_pop():
                if cfg.spread:
                    side=1 if f>now else -1
                    rank=sum(1 for k in frames if (k-now)*side>0 and abs(k-now)<=abs(f-now))
                    offset=ctx.region_data.view_rotation @ Vector((side*rank*cfg.spread,0,0))
                    gpu.matrix.translate(offset)
                for batch in batches[f]:
                    batch.draw(shader)
    finally:
        gpu.state.face_culling_set('NONE')
        gpu.state.depth_test_set(depth)
        gpu.state.blend_set(blend)


class MT_Ghosts(bpy.types.PropertyGroup):
    mode: EnumProperty(name='Timing', items=[
        ('STEP','Frame spacing','Show neighbors around the playhead'),
        ('KEYS','Action keys','Use nearest integer keys across the active action'),
        ('FIXED','Two frames','Pin any two sampled frames')])
    first: IntProperty(name='A',default=1)
    second: IntProperty(name='B',default=15)
    step: IntProperty(name='Frame gap',default=3,min=1,max=250)
    count: IntProperty(name='Per side',default=1,min=1,max=3)
    past: BoolProperty(name='Past',default=True)
    future: BoolProperty(name='Future',default=True)
    opacity: FloatProperty(name='Opacity',min=.02,max=.9,default=.24,subtype='FACTOR')
    spread: FloatProperty(name='Visual spacing',default=0,min=0,soft_max=2,subtype='DISTANCE',
                          description='Separate poses horizontally for readability. Zero shows true positions')
    xray: BoolProperty(name='Through body',default=True)
    visible: BoolProperty(name='Show ghosts',default=True)


class MOTION_OT_ghosts(bpy.types.Operator):
    bl_idname='motion_tools.ghosts'
    bl_label='Capture Ghosts'
    bl_description='Sample visible skinned meshes over the preview or scene range'
    clear: BoolProperty(default=False)
    def execute(self,ctx):
        if self.clear:
            _cache.pop(ctx.scene.session_uid,None)
        else:
            rig=rig_for(ctx)
            if not rig:
                self.report({'ERROR'},'Select an armature or one of its skinned meshes')
                return {'CANCELLED'}
            try:
                capture(ctx,rig)
            except ValueError as exc:
                self.report({'ERROR'},str(exc))
                return {'CANCELLED'}
        from .trajectory import redraw
        redraw(ctx)
        return {'FINISHED'}


class MOTION_OT_pick_control(bpy.types.Operator):
    bl_idname='motion_tools.select_control'
    bl_label='Select Rig Control'
    target: StringProperty()
    def execute(self,ctx):
        rig=ctx.object
        if not is_zero(rig) or self.target not in rig.pose.bones:
            return {'CANCELLED'}
        if ctx.mode=='OBJECT':
            bpy.ops.object.mode_set(mode='POSE')
        bone=rig.pose.bones[self.target]
        if bone.name not in {b.name for b in ctx.visible_pose_bones}:
            self.report({'WARNING'},'Enable the corresponding bone collection first')
            return {'CANCELLED'}
        for b in rig.pose.bones:
            b.select=False
        rig.data.bones.active=bone.bone
        bone.select=True
        return {'FINISHED'}


def zero_panel(layout,rig):
    def button(row,name,label):
        row.operator('motion_tools.select_control',text=label).target=name
    row=layout.row(align=True)
    button(row,'CTRL_COG','COG')
    button(row,'CTRL_pelvis','Pelvis')
    button(row,'head','Head')
    for part,title in [('arm_ik','Hand'),('leg_ik','Foot'),('arm_pole','Elbow'),('leg_pole','Knee')]:
        row=layout.row(align=True)
        for side in ('l','r'):
            button(row,'CTRL_'+part+'_'+side,title+' '+side.upper())
    button(layout,'CTRL_weapon','Weapon')
    for name in ('Body','IK Controls','FK Controls','Fingers','Weapon'):
        group=rig.data.collections.get(name)
        if group:
            layout.prop(group,'is_visible',text=name,toggle=True)
    for key,label in [('ik_arm','Arm IK'),('ik_leg','Leg IK'),('hands_follow_weapon','Weapon follow')]:
        row=layout.row(align=True)
        for side in ('l','r'):
            prop=key+'_'+side
            if prop in rig:
                row.prop(rig,'["'+prop+'"]',text=label+' '+side.upper(),slider=True)


class MOTION_PT_ghosts(bpy.types.Panel):
    bl_idname='MOTION_PT_ghosts'
    bl_label='Ghost Poses'
    bl_space_type='VIEW_3D'
    bl_region_type='UI'
    bl_category='Motion Tools'
    bl_order=-2

    def draw(self,ctx):
        layout=self.layout
        cfg=ctx.scene.mt_ghost
        data=active(ctx)
        if not rig_for(ctx):
            layout.label(text='Select a rig or its mesh')
        else:
            a,b=bounds(ctx.scene)
            layout.operator('motion_tools.ghosts',text=('Refresh' if data else 'Capture')+f' Ghosts   {a}–{b}')
        if ctx.scene.session_uid in _cache:
            row=layout.row()
            row.prop(cfg,'visible')
            row.operator('motion_tools.ghosts',text='Clear').clear=True
        if not data:
            return
        layout.prop(cfg,'mode')
        row=layout.row(align=True)
        if cfg.mode=='FIXED':
            row.prop(cfg,'first')
            row.prop(cfg,'second')
        else:
            row.prop(cfg,'past',toggle=True)
            row.prop(cfg,'future',toggle=True)
            if cfg.mode=='STEP':
                layout.prop(cfg,'step')
            layout.prop(cfg,'count')
        layout.prop(cfg,'opacity')
        layout.prop(cfg,'spread')
        if cfg.spread:
            layout.label(text='Display offset only',icon='INFO')
        layout.prop(cfg,'xray')
        frames=sorted(pick(data,cfg,ctx.scene.frame_current))
        layout.label(text='Frames   '+', '.join(map(str,frames)) if frames else 'No matching frames')
        layout.label(text='Cyan past   /   Orange future')
        layout.label(text='Refresh after pose edits')


@persistent
def reset(*args):
    _cache.clear()


classes=(MT_Ghosts,MOTION_OT_ghosts,MOTION_OT_pick_control,MOTION_PT_ghosts)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.Scene.mt_ghost=bpy.props.PointerProperty(type=MT_Ghosts)
    for group in (bpy.app.handlers.load_pre,bpy.app.handlers.undo_post,bpy.app.handlers.redo_post):
        group.append(reset)
    if not bpy.app.background:
        _handles.append(bpy.types.SpaceView3D.draw_handler_add(draw,(),'WINDOW','POST_VIEW'))


def unregister():
    while _handles:
        bpy.types.SpaceView3D.draw_handler_remove(_handles.pop(),'WINDOW')
    for group in (bpy.app.handlers.load_pre,bpy.app.handlers.undo_post,bpy.app.handlers.redo_post):
        group.remove(reset)
    reset()
    del bpy.types.Scene.mt_ghost
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
