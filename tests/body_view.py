"""Run only in a separate GUI process with event simulation enabled."""
import bpy,sys,traceback
from pathlib import Path
root=Path(__file__).resolve().parents[1]
assert Path(bpy.data.filepath)==root/'Zero-Point-Coordinated.blend'
sys.path.insert(0,str(root))
import motion_tools
for panel in (motion_tools.dynamics.MOTION_PT_dynamics,motion_tools.physics.MOTION_PT_physics,motion_tools.terrain.MT_PT_terrain,
              motion_tools.character.MOTION_PT_character,motion_tools.ghost.MOTION_PT_ghosts,
              motion_tools.trajectory.MOTION_PT_path,motion_tools.MOTION_PT_panel):
    if panel:
        panel.bl_options={"DEFAULT_CLOSED"}
motion_tools.training.MT_PT_training.bl_options=set()
motion_tools.register()
c=bpy.context
state={}
def run():
    try:
        return next(steps)
    except StopIteration:
        pass
    except Exception:
        traceback.print_exc()
    bpy.ops.wm.quit_blender()

def simulate():
    area=next(a for a in c.screen.areas if a.type=='VIEW_3D')
    region=next(r for r in area.regions if r.type=='WINDOW')
    w=c.window
    rig=c.object
    orig=rig.animation_data.action
    def hand():
        return rig.pose.bones['lowerarm_l'].tail.copy()
    initial=hand()
    def event(t,v,x=520,y=440):
        w.event_simulate(type=t,value=v,x=x,y=y)
    def begin():
        with c.temp_override(area=area,region=region):
            assert bpy.ops.motion_tools.auto_pose('INVOKE_DEFAULT',drag=True)=={'RUNNING_MODAL'}
    area.spaces.active.show_region_ui=True
    area.spaces.active.overlay.show_bones=False
    area.spaces.active.region_3d.view_location=(.47,0,.83)
    yield .6
    sidebar=next(r for r in area.regions if r.type=='UI')
    try:
        sidebar.active_panel_category='Motion Tools'
    except AttributeError:
        pass
    area.tag_redraw()
    yield .7
    bpy.ops.screen.screenshot(filepath=str(root/'docs'/'coordinated.png'))
    event('MOUSEMOVE','NOTHING')
    yield .3
    begin()
    yield .25
    event('MOUSEMOVE','NOTHING',538,451)
    yield .5
    bpy.ops.screen.screenshot(filepath=str(root/'docs'/'coordinated.png'))
    print('Preview distance',(hand()-initial).length,flush=True)
    assert (hand()-initial).length>.002
    event('ESC','PRESS')
    yield .4
    assert (hand()-initial).length<.0001 and rig.animation_data.action==orig
    print('PASS interactive cancel',flush=True)
    event('MOUSEMOVE','NOTHING')
    yield .3
    begin()
    yield .2
    event('MOUSEMOVE','NOTHING',538,451)
    yield .4
    event('LEFTMOUSE','PRESS',538,451)
    yield .35
    assert rig.animation_data.action!=orig and (hand()-initial).length>.002
    print('PASS interactive confirm',flush=True)
    motion_tools.unregister()
steps=simulate()
bpy.app.timers.register(run,first_interval=1.5)
