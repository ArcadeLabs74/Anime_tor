"""Exercise Space, Escape and Enter in a dedicated event-simulation window."""
import bpy,sys,traceback
from pathlib import Path
root=Path(__file__).resolve().parents[1]
assert Path(bpy.data.filepath)==root/'Zero-Point-Auto-Pose.blend'
sys.path.insert(0,str(root))
import motion_tools
motion_tools.register()
c=bpy.context

def simulate():
    area=next(a for a in c.screen.areas if a.type=='VIEW_3D')
    region=next(r for r in area.regions if r.type=='WINDOW')
    ad=c.object.animation_data
    old=ad.action
    count=len(bpy.data.actions)
    def event(key,x=350):
        if key=='MOUSEMOVE':
            c.window.event_simulate(type=key,value='NOTHING',x=x,y=350)
        else:
            for value in ['PRESS','RELEASE']:
                c.window.event_simulate(type=key,value=value,x=x,y=350)
    for end in ['ESC','RET']:
        c.scene.frame_set(1)
        event('MOUSEMOVE')
        yield .2
        with c.temp_override(area=area,region=region):
            assert bpy.ops.motion_tools.auto_pose('INVOKE_DEFAULT',drag=True)=={'RUNNING_MODAL'}
        for x in [354,358]:
            event('MOUSEMOVE',x)
            yield .15
            event('SPACE',x)
            yield .18
        print('Advanced to',c.scene.frame_current,flush=True)
        assert c.scene.frame_current==9
        event(end,358)
        yield .2
        assert (ad.action==old)==(end=='ESC')
        assert len(bpy.data.actions)==count+(end=='RET')
    print('PASS simulated pose sequence',flush=True)

def run():
    try:
        return next(steps)
    except StopIteration:
        pass
    except Exception:
        traceback.print_exc()
    bpy.ops.wm.quit_blender()

steps=simulate()
bpy.app.timers.register(run,first_interval=1.2)
