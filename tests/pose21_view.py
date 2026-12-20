"""Run in a separate Blender instance on the shipped Multi Pose example."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import traceback
import bpy

root = Path(__file__).resolve().parents[1]
assert Path(bpy.data.filepath) == root/'Zero-Point-Multi-Pose.blend'
tmp = TemporaryDirectory()
with ZipFile(root/'motion_tools-0.21.0.zip') as z:
    z.extractall(Path(tmp.name)/'motion_tools')
sys.path.insert(0, tmp.name)
import motion_tools as addon

addon.register()
ctx = bpy.context


def exercise():
    area = next(a for a in ctx.screen.areas if a.type == 'VIEW_3D')
    region = next(r for r in area.regions if r.type == 'WINDOW')
    area.spaces.active.show_region_ui = True
    yield .6
    sidebar = next(r for r in area.regions if r.type == 'UI')
    sidebar.active_panel_category = 'Motion Tools'
    area.tag_redraw()
    yield .8
    bpy.ops.screen.screenshot(filepath=str(root/'docs/multi-pose-panel.png'))
    with ctx.temp_override(area=area, region=region):
        source = ctx.object.animation_data.action
        assert bpy.ops.motion_tools.multi_pose(operation='STEP') == {'FINISHED'}
        assert bpy.ops.motion_tools.multi_pose(operation='PREVIEW') == {'FINISHED'}
        assert ctx.object.mt_multi.trial == ctx.object.animation_data.action != source
    yield .8
    with ctx.temp_override(area=area, region=region):
        assert bpy.ops.motion_tools.multi_pose(operation='DISCARD') == {'FINISHED'}
        assert ctx.object.animation_data.action == source and not ctx.object.mt_multi.trial
    print('PASS sidebar, step preview and discard', flush=True)


steps = exercise()


def run():
    try:
        return next(steps)
    except StopIteration:
        pass
    except Exception:
        traceback.print_exc()
    addon.unregister()
    tmp.cleanup()
    bpy.ops.wm.quit_blender()


bpy.app.timers.register(run, first_interval=.8)
