"""Opt-in handles for a local drag followed by one Cascadeur preview."""
import bpy
from bpy_extras.view3d_utils import region_2d_to_location_3d
from mathutils import Vector
from .posing import Solve, NAMES, COG
from .ghost import is_zero, has_preview


class MT_GGT_cascadeur(bpy.types.GizmoGroup):
    bl_idname = 'MT_GGT_cascadeur'
    bl_label = 'Cascadeur handles'
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'WINDOW'
    bl_options = {'3D', 'PERSISTENT', 'SHOW_MODAL_ALL'}

    @classmethod
    def poll(cls, ctx):
        return (ctx.window_manager.mt_drag_handles and ctx.mode == 'POSE'
                and is_zero(ctx.object) and not has_preview(ctx.object))

    def setup(self, ctx):
        self.handles = {}
        for key in NAMES:
            handle = self.gizmos.new('GIZMO_GT_move_3d')
            handle.draw_style = 'RING_2D'
            handle.scale_basis = .18
            handle.line_width = 3
            handle.color = (1, .55, .08) if key == COG else (.05, .85, 1)
            handle.color_highlight = (1, 1, .25)
            handle.alpha = .95
            handle.alpha_highlight = 1
            handle.use_draw_modal = True
            handle.target_set_operator('motion_tools.cascadeur_drag').target = key
            self.handles[key] = handle

    def draw_prepare(self, ctx):
        from .multipose import endpoints
        rig = ctx.object
        tips = endpoints(rig)
        for key, handle in self.handles.items():
            handle.matrix_basis = ctx.region_data.view_rotation.to_matrix().to_4x4()
            handle.matrix_basis.translation = rig.matrix_world @ tips[key]


class MT_OT_cascadeur_drag(bpy.types.Operator):
    bl_idname = 'motion_tools.cascadeur_drag'
    bl_label = 'Drag to preview with Cascadeur'
    bl_description = 'Drag in the view plane. Release to solve in Cascadeur with the other extremities pinned'
    bl_options = {'UNDO', 'BLOCKING'}
    target: bpy.props.StringProperty()
    _solve = None

    def invoke(self, ctx, event):
        from .multipose import validate, endpoints
        try:
            validate(ctx, ctx.object)
            if bpy.ops.motion_tools.select_control(target=self.target) != {'FINISHED'}:
                raise ValueError('Enable the control bone collection first')
            self._solve = Solve(ctx)
            self._origin = ctx.object.matrix_world @ endpoints(ctx.object)[self.target]
            self._start = Vector((event.mouse_region_x, event.mouse_region_y))
            self._axis = None
            ctx.window_manager.modal_handler_add(self)
            ctx.area.header_text_set('Drag ' + NAMES[self.target] + '  |  X Y Z constrain  |  Release to solve  |  Esc cancels')
            return {'RUNNING_MODAL'}
        except (ValueError, RuntimeError, KeyError) as exc:
            self.report({'WARNING'}, str(exc))
            return {'CANCELLED'}

    def cancel(self, ctx):
        if self._solve:
            self._solve.restore(ctx)
            self._solve = None
        if ctx.area:
            ctx.area.header_text_set(None)

    def modal(self, ctx, event):
        from .multipose import drag_preview
        if event.type in {'ESC', 'RIGHTMOUSE', 'WINDOW_DEACTIVATE'}:
            self.cancel(ctx)
            return {'CANCELLED'}
        release = event.type == 'LEFTMOUSE' and event.value == 'RELEASE'
        if event.type in {'X', 'Y', 'Z'} and event.value == 'PRESS':
            self._axis = None if self._axis == event.type else event.type
        elif event.type != 'MOUSEMOVE' and not release:
            return {'RUNNING_MODAL'}
        def project(point):
            return region_2d_to_location_3d(ctx.region, ctx.region_data, point, self._origin)
        mouse = Vector((event.mouse_region_x, event.mouse_region_y))
        move = project(mouse) - project(self._start)
        if self._axis:
            axis = 'XYZ'.index(self._axis)
            move = Vector([move[i] if i == axis else 0. for i in range(3)])
        if release:
            self.cancel(ctx)
            if (mouse-self._start).length < 3 or move.length < 1e-6:
                return {'FINISHED'}
            try:
                drag_preview(ctx, ctx.object, self.target, move)
            except Exception as exc:
                self.report({'WARNING'}, str(exc))
                return {'CANCELLED'}
            self.report({'INFO'}, 'Cascadeur preview ready · Advanced Auto Pose → Keep pose or Discard')
            return {'FINISHED'}
        try:
            settings = ctx.scene.mt_pose
            self._solve.preview(ctx, move, settings.follow, settings.lean)
            ctx.area.header_text_set(f'{NAMES[self.target]} · {self._axis or "View"} · Release for Cascadeur · Esc cancels')
        except ValueError as exc:
            self._solve.restore(ctx)
            ctx.area.header_text_set(str(exc))
        except Exception:
            self.cancel(ctx)
            raise
        ctx.area.tag_redraw()
        return {'RUNNING_MODAL'}
