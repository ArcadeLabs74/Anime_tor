"""Capture the demo in a dedicated Blender window, then close that process."""
import bpy,sys,traceback
from pathlib import Path
from mathutils import Vector as V
root=Path(__file__).resolve().parents[1]
assert Path(bpy.data.filepath)==root/'Zero-Point-Balance.blend'
sys.path.insert(0,str(root))
import motion_tools
motion_tools.register()
c=bpy.context

def run():
    try:
        return next(steps)
    except StopIteration:
        pass
    except Exception:
        traceback.print_exc()
    bpy.ops.wm.quit_blender()

def demo():
    area=next(a for a in c.screen.areas if a.type=='VIEW_3D')
    region=next(r for r in area.regions if r.type=='WINDOW')
    sp=area.spaces.active
    sp.show_region_ui=True
    sp.region_3d.view_location=(.48,-.06,.85)
    sp.overlay.show_bones=False
    yield .6
    sidebar=next(r for r in area.regions if r.type=='UI')
    try:
        sidebar.active_panel_category='Motion Tools'
    except AttributeError:
        pass
    c.object.animation_data.action=bpy.data.actions['Lean | Draft']
    c.scene.frame_set(15)
    with c.temp_override(area=area,region=region):
        bpy.ops.motion_tools.dynamics(mode='PREVIEW')
    area.tag_redraw()
    yield 1.25
    bpy.ops.screen.screenshot(filepath=str(root/'docs'/'balance.png'))
    with c.temp_override(area=area,region=region):
        bpy.ops.motion_tools.dynamics(mode='APPLY')
    c.scene.frame_set(23)
    area.tag_redraw()
    yield .8
    bpy.ops.screen.screenshot(filepath=str(root/'docs'/'collision.png'))
    c.scene.mt_dynamics.task='l'
    with c.temp_override(area=area,region=region):
        assert bpy.ops.motion_tools.dynamics(mode='PREVIEW')=={'FINISHED'}
    area.tag_redraw()
    yield 1
    bpy.ops.screen.screenshot(filepath=str(root/'docs'/'clearance.png'))
    print('PASS balance and collision viewport',flush=True)
    motion_tools.unregister()
steps=demo()
bpy.app.timers.register(run,first_interval=1.5)
