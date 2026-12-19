"""Dedicated GUI capture. After -- pass directory, baseline, candidate, count, walk/run/jump."""
import bpy
import sys
import traceback
from mathutils import Vector
from pathlib import Path

def capture():
    directory,base,trial,length,kind=sys.argv[sys.argv.index('--')+1:]
    n=int(length)
    assert kind in ('walk','run','jump') and n>=5 and base!=trial
    root=Path(directory)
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
    # Match camera paths between actions. Keep the vertical axis fixed for jumps.
    paths=[]
    for name in (base,trial):
        rig.animation_data.action=bpy.data.actions[name]
        path=[]
        for frame in range(1,n+1):
            scene.frame_set(frame)
            ev=rig.evaluated_get(ctx.evaluated_depsgraph_get())
            path.append((ev.matrix_world@ev.pose.bones['pelvis'].head).y)
        paths.append(path)
    midpoint=[(a+b)/2 for a,b in zip(*paths)]
    def focus(frame):
        samples=midpoint[max(0,frame-5):frame+4]
        return (0,sum(samples)/len(samples)-.04,1.15 if kind=='jump' else 1.00)
    picks={'walk':[9,17,32,41,56],'run':[5,10,13,22,32],
           'jump':[8,13,22,31,35]}[kind]
    if max(picks)>n:
        picks=[1+round((n-1)*i/4) for i in range(5)]
    yield .6
    for k,name in enumerate((base,trial)):
        rig.animation_data.action=bpy.data.actions[name]
        views=[(str(k),(5,-1.7,-.85),range(1,n+1))]
        if k:
            views.extend([(label,axis,picks) for label,axis in
                          [('front',(0,5,-.25)),('side',(5,0,-.25)),('rear',(0,-5,-.25))]])
        for label,axis,frames in views:
            for frame in frames:
                scene.frame_set(frame)
                view=sp.region_3d
                view.view_perspective='ORTHO'
                view.view_rotation=Vector(axis).to_track_quat('-Z','Y')
                view.view_location=focus(frame)
                view.view_distance=2.55 if kind=='jump' else 2.12
                scene.render.filepath=str(root/f'{label}-{frame:03}.png')
                with ctx.temp_override(area=area,region=region):
                    assert bpy.ops.render.opengl(write_still=True,view_context=True)=={'FINISHED'}
                yield .002
    (root/'capture.txt').write_text(' '.join(map(str,[kind,n,*picks]))+'\n')
    print('PASS three-view capture',kind,n,flush=True)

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
