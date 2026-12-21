import bpy
from . import contacts, trajectory, character, ghost, posing, physics, dynamics, terrain, training, between, advanced, locomotion, natural, library, sequence, blending, multipose, detail_pose
from .lock import MOTION_OT_lock


def measure(context, rig, name, start, end):
    scene = context.scene
    frame, sub = scene.frame_current, scene.frame_subframe
    peak, when = 0.0, start
    try:
        for f in range(start, end + 1):
            scene.frame_set(f)
            obj = rig.evaluated_get(context.evaluated_depsgraph_get())
            xy = (obj.matrix_world @ obj.pose.bones[name].head).xy
            if f == start:
                first = xy
            distance = (xy - first).length
            if distance > peak:
                peak, when = distance, f
    finally:
        scene.frame_set(frame, subframe=sub)
    return peak, when


class MOTION_OT_drift(bpy.types.Operator):
    bl_idname = "motion_tools.drift"
    bl_label = "Measure Foot Drift"
    bl_description = "Measure world XY displacement of the active bone head from the first frame"

    @classmethod
    def poll(cls, context):
        return context.mode == 'POSE' and context.active_pose_bone is not None

    def execute(self, context):
        scene = context.scene
        start, end = scene.motion_start, scene.motion_end
        if end <= start:
            self.report({'ERROR'}, "End must be after start")
            return {'CANCELLED'}
        name = context.active_pose_bone.name
        peak, when = measure(context, context.object, name, start, end)
        result = f"{name} | {start}–{end} | {peak:.5f} BU at frame {when}"
        context.window_manager.motion_result = result
        self.report({'INFO'}, result)
        return {'FINISHED'}


class MOTION_PT_panel(bpy.types.Panel):
    bl_label = "Foot Contact"
    bl_order = 1
    bl_idname = "MOTION_PT_contact"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Motion Tools"

    def draw(self, context):
        layout = self.layout
        scene = context.scene
        if not MOTION_OT_drift.poll(context):
            layout.label(text="Select a foot IK control in Pose Mode")
            return
        bone = context.active_pose_bone
        cfg = bone.motion_contact
        layout.label(text=bone.name, icon='BONE_DATA')
        a, b = contacts.interval(scene, cfg)
        if not cfg.manual:
            layout.prop(cfg, 'custom', text=f"Custom range  ({a}–{b})")
        if cfg.custom or cfg.manual:
            row = layout.row(align=True)
            row.prop(scene, "motion_start")
            row.prop(scene, "motion_end")
        layout.prop(cfg, "mode")
        layout.prop(cfg, "manual")
        layout.prop(cfg, "advanced", icon='TRIA_DOWN' if cfg.advanced else 'TRIA_RIGHT', emboss=False)
        if cfg.advanced:
            box = layout.box()
            box.prop_search(cfg, "heel", context.object.data, "bones")
            box.prop_search(cfg, "toe", context.object.data, "bones")
            box.label(text="Empty uses control head / tail")
            box.prop(cfg, "ground")
            if not cfg.manual:
                for key in ("tolerance", "speed", "minimum"):
                    box.prop(cfg, key)
        layout.operator("motion_tools.scan", icon='VIEWZOOM')
        if cfg.spans:
            box = layout.box()
            box.label(text=f"{len(cfg.spans)} plants   ·   drift in BU")
            for item in list(cfg.spans)[6*cfg.page:6*cfg.page+6]:
                row = box.row(align=True)
                row.operator("motion_tools.jump", text="", icon='PLAY').frame = item.start
                row.prop(item, 'enabled', text=f"{item.start}–{item.end}   {item.pivot.title()}   {item.drift:.4f}")
            if len(cfg.spans) > 6:
                row = box.row()
                row.operator("motion_tools.page", text="Back").step = -1
                row.label(text=f"{cfg.page+1} / {(len(cfg.spans)+5)//6}")
                row.operator("motion_tools.page", text="Next").step = 1
            layout.prop(cfg, "blend")
            layout.prop(cfg, "protect")
            if cfg.protect:
                layout.label(text="Keyed poses can retain drift")
            layout.label(text="Bakes changed axes at whole frames")
            layout.operator("motion_tools.apply_contacts", icon='DUPLICATE')
        layout.separator()
        layout.prop(cfg, "quick", icon='TRIA_DOWN' if cfg.quick else 'TRIA_RIGHT', emboss=False)
        if not cfg.quick:
            return
        if not (cfg.custom or cfg.manual):
            row = layout.row(align=True)
            row.prop(scene, "motion_start")
            row.prop(scene, "motion_end")
        layout.operator("motion_tools.drift")
        layout.operator("motion_tools.lock")
        if context.window_manager.motion_result:
            layout.label(text="Last peak displacement in world XY")
            layout.label(text=context.window_manager.motion_result)


def register():
    multipose.register()
    detail_pose.register()
    dynamics.register()
    physics.register()
    terrain.register()
    between.register()
    advanced.register()
    locomotion.register()
    natural.register()
    sequence.register()
    blending.register()
    bpy.utils.register_class(library.MT_OT_take)
    bpy.utils.register_class(library.MT_PT_library)
    for cls in character.classes:
        bpy.utils.register_class(cls)
    ghost.register()
    posing.register()
    training.register()
    trajectory.register()
    for cls in contacts.classes:
        bpy.utils.register_class(cls)
    bpy.types.PoseBone.motion_contact = bpy.props.PointerProperty(type=contacts.MT_Contact)
    bpy.types.Scene.motion_start = bpy.props.IntProperty(name="Start", default=8)
    bpy.types.Scene.motion_end = bpy.props.IntProperty(name="End", default=16)
    bpy.types.WindowManager.motion_result = bpy.props.StringProperty(options={'SKIP_SAVE'})
    bpy.utils.register_class(MOTION_OT_drift)
    bpy.utils.register_class(MOTION_OT_lock)
    bpy.utils.register_class(MOTION_PT_panel)


def unregister():
    trajectory.unregister()
    bpy.utils.unregister_class(library.MT_PT_library)
    bpy.utils.unregister_class(library.MT_OT_take)
    blending.unregister()
    sequence.unregister()
    natural.unregister()
    locomotion.unregister()
    advanced.unregister()
    between.unregister()
    terrain.unregister()
    physics.unregister()
    dynamics.unregister()
    training.unregister()
    posing.unregister()
    ghost.unregister()
    for cls in reversed(character.classes):
        bpy.utils.unregister_class(cls)
    bpy.utils.unregister_class(MOTION_PT_panel)
    bpy.utils.unregister_class(MOTION_OT_lock)
    bpy.utils.unregister_class(MOTION_OT_drift)
    del bpy.types.WindowManager.motion_result
    del bpy.types.Scene.motion_end
    del bpy.types.Scene.motion_start
    del bpy.types.PoseBone.motion_contact
    for cls in reversed(contacts.classes):
        bpy.utils.unregister_class(cls)
    detail_pose.unregister()
    multipose.unregister()
