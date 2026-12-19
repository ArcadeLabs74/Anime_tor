"""Capture before, after and phase-matched CMU in a temporary Blender window."""
import bpy
import sys
import traceback
from mathutils import Vector
from pathlib import Path

def capture():
    root=Path(sys.argv[-1])
    base=Path(__file__).resolve().parents[1]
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
    scene.render.resolution_x=320
    scene.render.resolution_y=400
    scene.render.resolution_percentage=100
    scene.render.image_settings.file_format='PNG'
    scene.render.image_settings.compression=10
    scene.render.use_border=False
    yield .6
    kind=Path(bpy.data.filepath).stem.split('-')[-1]
    n=scene.frame_end
    code={'Walk':'02_01','Run':'02_03','Jump':'02_04'}[kind]
    def load(file,prefix):
        with bpy.data.libraries.load(str(base/file)) as (src,dst):
            dst.actions=[next(a for a in src.actions if a.startswith(prefix))]
        return dst.actions[0]
    trial=rig.animation_data.action
    before=load('Zero-Point-Natural-'+kind+'.blend',kind+' | Natural')
    ref=load('Zero-Point-CMU-Library-017.blend','CMU '+code)
    from numpy import interp
    def match(f):
        if kind=='Jump':
            return interp(f,[1,8,13,31,36,45],[1,16,25,42,49,71])
        if kind=='Walk':
            return f+16
        return interp(f,[1,11,21,31,41],[5,10,21,32,41])
    for label,axis in [('side',(5,0,-.18)),('front',(0,5,-.18)),('rear',(0,-5,-.18))]:
        for tag,action in [('new',trial),('old',before),('cmu',ref)]:
            if '--candidate-only' in sys.argv and tag!='new':
                continue
            rig.animation_data.action=action
            for obj in scene.objects:
                if obj.type=='MESH' and not obj.find_armature():
                    obj.hide_set(tag=='cmu' or kind!='Walk')
            for frame in range(1,n+1,2):
                t=min(action.frame_range.y,match(frame)) if tag=='cmu' else frame
                scene.frame_set(int(t),subframe=t-int(t))
                view=sp.region_3d
                view.view_perspective='ORTHO'
                view.view_rotation=Vector(axis).to_track_quat('-Z','Y')
                view.view_location=(0,rig.pose.bones['pelvis'].head.y-.04,1.15 if kind=='Jump' else 1.)
                view.view_distance=2.52 if kind=='Jump' else 2.14
                scene.render.filepath=str(root/f'{kind}-{label}-{tag}-{frame//2:03}.png')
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
