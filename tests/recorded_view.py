"""Capture the panel and optional comparison frames in a dedicated Blender window."""
import bpy,sys,traceback
from pathlib import Path
root=Path(__file__).resolve().parents[1]
assert Path(bpy.data.filepath)==root/'Zero-Point-Recorded.blend'
sys.path.insert(0,str(root))
import motion_tools
for panel in (motion_tools.dynamics.MOTION_PT_dynamics,motion_tools.physics.MOTION_PT_physics,motion_tools.terrain.MT_PT_terrain,
              motion_tools.character.MOTION_PT_character,motion_tools.ghost.MOTION_PT_ghosts,
              motion_tools.trajectory.MOTION_PT_path,motion_tools.MOTION_PT_panel):
    if panel:
        panel.bl_options={"DEFAULT_CLOSED"}
motion_tools.posing.MOTION_PT_auto_pose.bl_options={"DEFAULT_CLOSED"}
motion_tools.natural.MT_PT_natural.bl_options={"DEFAULT_CLOSED"}
motion_tools.advanced.MT_PT_advanced.bl_options={"DEFAULT_CLOSED"}
motion_tools.locomotion.MT_PT_gait.bl_options={"DEFAULT_CLOSED"}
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
    from mathutils import Vector as V
    rig=c.object
    s=c.scene
    sp=area.spaces.active
    sp.show_region_ui=True
    sp.overlay.show_bones=False
    sp.region_3d.view_location=(.36,-.05,.85)
    yield .7
    sidebar=next(r for r in area.regions if r.type=='UI')
    sidebar.active_panel_category='Motion Tools'
    rig.animation_data.action=bpy.data.actions['Step | Two keys']
    s.frame_set(9)
    area.tag_redraw()
    yield 1.
    bpy.ops.screen.screenshot(filepath=str(root/'docs'/'recorded-controls.png'))
    with c.temp_override(area=area,region=region):
        assert bpy.ops.motion_tools.between(mode='PREVIEW')=={'FINISHED'}
    s.frame_set(9)
    area.tag_redraw()
    yield 1.
    bpy.ops.screen.screenshot(filepath=str(root/'docs'/'recorded-preview.png'))
    with c.temp_override(area=area,region=region):
        assert bpy.ops.motion_tools.between(mode='CANCEL')=={'FINISHED'}
    print('PASS interactive preview and discard',flush=True)
    if '--' in sys.argv:
        frames=Path(sys.argv[-1])
        sp.show_region_ui=False
        sp.region_3d.view_location=(0,-.24,.83)
        sp.region_3d.view_distance=2.72
        sp.region_3d.view_perspective='ORTHO'
        sp.overlay.show_overlays=False
        sp.shading.background_type='VIEWPORT'
        sp.shading.background_color=(.028,.042,.064)
        sp.shading.color_type='SINGLE'
        sp.shading.single_color=(.66,.8,.92)
        sp.shading.show_cavity=True
        s.render.resolution_x=480
        s.render.resolution_y=680
        s.render.resolution_percentage=100
        s.render.image_settings.file_format='PNG'
        yield .6
        for k,name in enumerate(['Linear','Learned','Recorded']):
            rig.animation_data.action=bpy.data.actions['Step | '+name]
            for f in range(1,18):
                s.frame_set(f)
                sp.region_3d.view_perspective="ORTHO"
                sp.region_3d.view_rotation=V((5,2,-.55)).to_track_quat("-Z","Y")
                sp.region_3d.view_location=(0,-.24,.83)
                sp.region_3d.view_distance=2.6
                s.render.filepath=str(frames/f'{k}-{f:02}.png')
                with c.temp_override(area=area,region=region):
                    bpy.ops.render.opengl(write_still=True,view_context=True)
                yield .015
    motion_tools.unregister()
steps=simulate()
bpy.app.timers.register(run,first_interval=1.5)
