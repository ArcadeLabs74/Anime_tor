"""Capture the two recorded locomotion actions in an isolated window."""
import bpy
import sys
import traceback
from mathutils import Vector
from pathlib import Path

def capture():
    root=Path(sys.argv[-1])
    root.mkdir(exist_ok=True,parents=True)
    ctx=bpy.context
    scene=ctx.scene
    rig=ctx.object
    area=next(a for a in ctx.screen.areas if a.type=='VIEW_3D')
    region=next(r for r in area.regions if r.type=='WINDOW')
    sp=area.spaces.active
    sp.show_region_ui=False
    sp.overlay.show_overlays=False
    sp.shading.type='SOLID'
    sp.shading.background_type='VIEWPORT'
    sp.shading.background_color=(.028,.042,.064)
    sp.shading.color_type='SINGLE'
    sp.shading.single_color=(.67,.81,.93)
    sp.shading.show_cavity=True
    sp.shading.cavity_type='WORLD'
    scene.render.resolution_x=432
    scene.render.resolution_y=480
    scene.render.resolution_percentage=100
    scene.render.image_settings.file_format='PNG'
    scene.render.image_settings.compression=10
    scene.render.use_border=False
    yield .6
    for k,code in [('walk','02_01'),('run','02_03')]:
        action=next(a for a in bpy.data.actions if a.get('cmu_id')==code)
        rig.animation_data.action=action
        n=int(action.frame_range[1])
        picks=[1+round((n-1)*i/5) for i in range(6)]
        for label,axis,frames in [('play',(5,1.6,-.65),range(1,n+1)),('front',(0,5,-.25),picks),('side',(5,0,-.25),picks),('rear',(0,-5,-.25),picks)]:
            for frame in frames:
                scene.frame_set(frame)
                view=sp.region_3d
                view.view_perspective='ORTHO'
                view.view_rotation=Vector(axis).to_track_quat('-Z','Y')
                view.view_location=(0,rig.pose.bones['pelvis'].head.y-.03,.98)
                view.view_distance=2.06
                scene.render.filepath=str(root/f'{k}-{label}-{frame:03}.png')
                with ctx.temp_override(area=area,region=region):
                    assert bpy.ops.render.opengl(write_still=True,view_context=True)=={'FINISHED'}
                yield .002
    print('PASS capture',flush=True)

def run():
    try:
        return next(steps)
    except StopIteration:
        pass
    except Exception:
        traceback.print_exc()
    bpy.ops.wm.quit_blender()

steps=capture()
bpy.app.timers.register(run,first_interval=1.)
