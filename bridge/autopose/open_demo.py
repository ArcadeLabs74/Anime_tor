"""Start the live bridge in a disposable Blender session. Never save preferences."""
from pathlib import Path
import sys
import bpy
root=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(root))
import motion_tools
motion_tools.register()
ctx=bpy.context
rig=ctx.object
rig.animation_data.action=bpy.data.actions['Pose | Neutral']
ctx.scene.frame_set(13)
bones = '--bones' in sys.argv
drag = '--drag' in sys.argv or bones
if drag:
    if ctx.mode == 'OBJECT':
        bpy.ops.object.mode_set(mode='POSE')
    ctx.window_manager.mt_drag_handles=not bones
else:
    bpy.ops.motion_tools.multi_pose(operation='REACH')
for area in ctx.screen.areas:
    if area.type=='VIEW_3D':
        area.spaces.active.show_region_ui=True
        area.spaces.active.show_gizmo=True
        if drag:
            view = area.spaces.active.region_3d
            view.view_perspective = "ORTHO"
            view.view_location = (0, 0, .94)
            view.view_distance = 2.95
            from mathutils import Euler
            view.view_rotation = Euler((1.40, 0, -.32)).to_quaternion()
            if bones:
                with ctx.temp_override(area=area):
                    bpy.ops.motion_tools.pose_view(focus='ALL')
                    area.spaces.active.overlay.show_floor=False
                    area.spaces.active.overlay.show_extras=False
                    area.spaces.active.overlay.show_relationship_lines=False
        area.spaces.active.overlay.show_text=True
        def panel(area=area):
            try:
                region=next(r for r in area.regions if r.type=='UI')
                region.active_panel_category='Bones' if bones else 'Motion Tools'
                area.tag_redraw()
            except (AttributeError,RuntimeError,ReferenceError,StopIteration):
                pass
        bpy.app.timers.register(panel,first_interval=.8)
try:
    bpy.ops.motion_tools.multi_pose(operation='STATUS')
    if drag:
        print('All bones enabled' if bones else 'Drag handles enabled',flush=True)
    else:
        bpy.ops.motion_tools.multi_pose(operation='LIVE')
        print('Preview ready',rig.mt_multi.bridge_job,rig.mt_multi.error,flush=True)
except RuntimeError as e:
    print('Open Motion Tools > Advanced Auto Pose to connect:',e,flush=True)
