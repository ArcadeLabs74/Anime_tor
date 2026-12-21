"""Manual Zero Point posing alongside the five Cascadeur handles."""
from math import radians
import bpy
from mathutils import Matrix, Quaternion, Vector
from .ghost import is_zero, has_preview

DIGITS = ('thumb', 'index', 'middle', 'ring', 'pinky')


def fingers(side):
    return [f'{digit}_{joint:02}_{side}' for digit in DIGITS for joint in range(1, 4)]


def expose(ctx):
    rig = ctx.object
    space = ctx.space_data
    ctx.window_manager.mt_drag_handles = False
    space.overlay.show_overlays = space.overlay.show_bones = True
    space.show_object_viewport_armature = space.show_object_select_armature = True
    rig.show_in_front = True
    rig.data.show_bone_custom_shapes = False
    rig.data.display_type = 'OCTAHEDRAL'
    for group in rig.data.collections_all:
        group.is_solo = False
        group.is_visible = True
    for bone in rig.pose.bones:
        bone.hide = bone.bone.hide = bone.bone.hide_select = False
    ctx.view_layer.update()


def frame(ctx, side):
    rig = ctx.object
    world = rig.matrix_world
    bones = rig.pose.bones
    view = ctx.space_data.region_3d
    if side:
        # Look along the palm normal, with the fingers pointing up.
        wrist = world @ bones['hand_'+side].head
        y = (world @ bones['middle_01_'+side].head - wrist).normalized()
        across = world @ bones['index_01_'+side].head - world @ bones['pinky_01_'+side].head
        z = across.cross(y).normalized()
        if z.dot(wrist - world @ bones['CTRL_COG'].head) < 0:
            z.negate()
        if z.length > .9:
            view.view_rotation = Matrix((y.cross(z), y, z)).transposed().to_quaternion()
        # Avoid seeing the opposite hand through the mesh in X-ray mode.
        visible = set(fingers(side))
        for bone in bones:
            bone.hide = bone.name not in visible
        points = [wrist]
        for name in fingers(side):
            points.extend([world @ bones[name].head, world @ bones[name].tail])
    else:
        points = [world @ bone.head for bone in bones]
    view.view_perspective = 'ORTHO'
    lo = Vector(map(min, zip(*points)))
    hi = Vector(map(max, zip(*points)))
    view.view_location = (lo + hi) * .5
    view.view_distance = max(.01, max((p-view.view_location).length for p in points) * 3.5)
    # Center in the portion of the viewport left of the sidebar.
    regions = {r.type: r for r in ctx.area.regions}
    if ctx.preferences.system.use_region_overlap and 'UI' in regions:
        ratio = regions['UI'].width / max(1, regions['WINDOW'].width)
        view.view_location += view.view_rotation @ Vector((ratio * view.view_distance * .65, 0, 0))
    ctx.area.tag_redraw()


class MT_OT_pose_view(bpy.types.Operator):
    bl_idname = 'motion_tools.pose_view'
    bl_label = 'Show all bones'
    bl_description = 'Switch off Cascadeur handles and show the full rig or isolate one hand'
    bl_options = {'UNDO'}
    focus: bpy.props.EnumProperty(items=[('ALL', 'All bones', ''), ('l', 'Left hand', ''),
                                         ('r', 'Right hand', ''), ('BODY', 'Full body', '')])

    def execute(self, ctx):
        if ctx.mode != 'POSE' or not is_zero(ctx.object) or has_preview(ctx.object):
            return {'CANCELLED'}
        side = self.focus if self.focus in {'l', 'r'} else None
        if side and any(k not in ctx.object.pose.bones for k in [*fingers(side), 'hand_'+side]):
            self.report({'WARNING'}, 'Missing Zero Point finger bones')
            return {'CANCELLED'}
        expose(ctx)
        if self.focus != 'ALL':
            frame(ctx, side)
        if side:
            bpy.ops.motion_tools.select_control(target='index_01_'+side)
            ctx.window_manager.mt_hand = side
        return {'FINISHED'}


class MT_OT_joint_step(bpy.types.Operator):
    bl_idname = 'motion_tools.joint_step'
    bl_label = 'Fine rotation'
    bl_description = 'Rotate the active quaternion joint around its local axis by the step angle'
    bl_options = {'UNDO'}
    axis: bpy.props.IntProperty(min=0, max=2)
    reverse: bpy.props.BoolProperty()

    def execute(self, ctx):
        bone = ctx.active_pose_bone
        if not bone or has_preview(ctx.object) or not bone.select:
            return {'CANCELLED'}
        if bone.rotation_mode != 'QUATERNION' or any(bone.lock_rotation) or bone.lock_rotation_w:
            self.report({'WARNING'}, 'Choose an unlocked quaternion bone')
            return {'CANCELLED'}
        angle = ctx.window_manager.mt_angle * (-1 if self.reverse else 1)
        axis = Vector((0, 0, 0))
        axis[self.axis] = 1
        bone.rotation_quaternion = bone.rotation_quaternion @ Quaternion(axis, angle)
        return {'FINISHED'}


class MT_OT_key_joints(bpy.types.Operator):
    bl_idname = 'motion_tools.key_joints'
    bl_label = 'Key selected rotations'
    bl_description = 'Insert only rotation keys on selected pose bones at this frame in the active action'
    bl_options = {'UNDO'}

    def execute(self, ctx):
        bones = ctx.selected_pose_bones
        if not bones or has_preview(ctx.object):
            return {'CANCELLED'}
        for bone in bones:
            prop = {'QUATERNION': 'rotation_quaternion', 'AXIS_ANGLE': 'rotation_axis_angle'}.get(
                bone.rotation_mode, 'rotation_euler')
            if not bone.keyframe_insert(data_path=prop, group=bone.name):
                self.report({'WARNING'}, 'Could not key ' + bone.name)
                return {'FINISHED'}
        self.report({'INFO'}, f'Keyed rotation on {len(bones)} bone(s)')
        return {'FINISHED'}


class MT_PT_detail_pose(bpy.types.Panel):
    bl_label = 'Bones & Fingers'
    bl_idname = 'MT_PT_detail_pose'
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = 'Bones'
    bl_order = -31

    @classmethod
    def poll(cls, ctx):
        return ctx.mode == 'POSE' and is_zero(ctx.object)

    def draw(self, ctx):
        ui, wm, rig = self.layout, ctx.window_manager, ctx.object
        if has_preview(rig):
            ui.label(text='Finish the preview before editing')
            if rig.mt_multi.trial:
                row = ui.row(align=True)
                row.operator('motion_tools.multi_pose', text='Keep pose').operation = 'KEEP'
                row.operator('motion_tools.multi_pose', text='Discard').operation = 'DISCARD'
            return
        row = ui.row(align=True)
        row.operator('motion_tools.pose_view', text='Show all bones', icon='BONE_DATA').focus = 'ALL'
        row.operator('motion_tools.pose_view', text='Full body').focus = 'BODY'
        row = ui.row(align=True)
        for side, label in [('l', 'Focus left'), ('r', 'Focus right')]:
            row.operator('motion_tools.pose_view', text=label, icon='ZOOM_SELECTED').focus = side
        if wm.mt_drag_handles:
            ui.label(text='Show all bones to edit joints')
            return
        if any(b.hide for b in rig.pose.bones):
            ui.label(text='Full body restores all bones')
        else:
            ui.prop(wm, 'mt_hand', expand=True)
        for digit in DIGITS:
            row = ui.row(align=True)
            row.label(text=digit.title())
            for joint in range(1, 4):
                name = f'{digit}_{joint:02}_{wm.mt_hand}'
                row.operator('motion_tools.select_control', text=str(joint),
                             depress=bool(ctx.active_pose_bone and ctx.active_pose_bone.name == name)).target = name
        bone = ctx.active_pose_bone
        if bone and bone.select:
            box = ui.box()
            box.label(text=bone.name, icon='BONE_DATA')
            if bone.rotation_mode == 'QUATERNION':
                box.prop(wm, 'mt_angle')
                row = box.row(align=True)
                for i, axis in enumerate('XYZ'):
                    for sign in ('−', '+'):
                        op = row.operator('motion_tools.joint_step', text=axis+sign)
                        op.axis, op.reverse = i, sign == '−'
            box.operator('motion_tools.key_joints', icon='KEY_HLT')
        if any(b.hide for b in rig.pose.bones):
            return
        header, body = ui.panel('mt_detail_bones', default_closed=True)
        header.label(text=f'Bone picker · {len(rig.pose.bones)}')
        if body:
            for group in rig.data.collections_all:
                if not group.bones:
                    continue
                body.label(text=group.name)
                grid = body.grid_flow(columns=2, align=True)
                for b in group.bones:
                    grid.operator('motion_tools.select_control', text=b.name).target = b.name
        ui.prop(rig.data, 'show_bone_custom_shapes', text='Custom control shapes')


classes = (MT_OT_pose_view, MT_OT_joint_step, MT_OT_key_joints, MT_PT_detail_pose)


def register():
    wm = bpy.types.WindowManager
    wm.mt_hand = bpy.props.EnumProperty(items=[('l', 'Left fingers', ''), ('r', 'Right fingers', '')])
    wm.mt_angle = bpy.props.FloatProperty(name='Local step', subtype='ANGLE', default=radians(1),
                                           min=radians(.01), max=radians(90), precision=3)
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
    del bpy.types.WindowManager.mt_angle
    del bpy.types.WindowManager.mt_hand
