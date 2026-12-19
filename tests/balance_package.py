"""Run against the saved balance example with -Y and a clean Blender process."""
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
from mathutils import Vector as V
import bpy,sys
root=Path(__file__).resolve().parents[1]
with TemporaryDirectory() as tmp:
    with ZipFile(root/'motion_tools-0.18.0.zip') as z:
        z.extractall(Path(tmp)/'motion_tools')
    sys.path.insert(0,tmp)
    import motion_tools as addon
    from motion_tools import dynamics as d
    addon.register()
    c=bpy.context
    s=c.scene
    rig=c.object
    ad=rig.animation_data
    opts=s.mt_dynamics
    assert opts.obstacle and opts.obstacle.name=='Practice obstacle'
    run=bpy.ops.motion_tools.dynamics
    assert ad.action.name=='Lean | Balanced'
    s.frame_set(15,subframe=.25)
    assert run(mode='SCAN')=={'FINISHED'}
    balanced,_=d.active(s,rig)
    assert s.frame_current_final==15.25
    print('Reopened',d.outside(balanced),min(r.margin for r in balanced),d.alerts(balanced,1))
    assert d.outside(balanced)==0
    ad.action=bpy.data.actions['Lean | Draft']
    orig=ad.action
    count=len(bpy.data.actions)
    assert run(mode='PREVIEW')=={'FINISHED'}
    src,preview=d.active(s,rig)
    assert len(bpy.data.actions)==count and ad.action==orig
    assert s.frame_current_final==15.25
    assert d.outside(src)==17 and d.outside(preview)==0
    assert len(d.alerts(src,1))==2
    print('Preview',d.score(src),d.score(preview),d.alerts(src,1))
    assert run(mode='APPLY')=={'FINISHED'}
    result,_=d.active(s,rig)
    assert d.safe(src,result)
    err=max((a.tips[k]-b.tips[k]).length for a,b in zip(src,result) for k in a.tips)
    shift=max((a.location-b.location).length for a,b in zip(src,result))
    assert err<.0005 and shift<=opts.limit+.00001
    assert max((a.pose.center-b.pose.center).length for a,b in zip(balanced,result))<1e-5
    assert all((src[i].location-result[i].location).length<1e-6 for i in (0,-1))
    assert ad.action!=orig and orig.use_fake_user and s.frame_current_final==15.25
    print('PASS pins, endpoints and retained action. Peak error, shift',err,shift)
    opts.task='l'
    old=ad.action
    count=len(bpy.data.actions)
    assert run(mode='PREVIEW')=={'FINISHED'}
    before,after=d.active(s,rig)
    assert ad.action==old and len(bpy.data.actions)==count
    assert len(d.alerts(before,1))==2 and not d.alerts(after,1)
    assert run(mode='APPLY')=={'FINISHED'}
    cleared,_=d.active(s,rig)
    assert d.matches(cleared,after) and not d.alerts(cleared,1)
    assert d.outside(cleared)==0 and ad.action!=old and old.use_fake_user
    wrist='CTRL_arm_ik_l'
    delta=max((a.tips[wrist]-b.tips[wrist]).length for a,b in zip(before,cleared))
    assert 0<delta<=opts.hand_limit+.0005
    assert s.frame_current_final==15.25
    ad.action=bpy.data.actions['Lean | Hand clear']
    assert run(mode='SCAN')=={'FINISHED'}
    assert d.matches(d.active(s,rig)[0],cleared)
    print('PASS hand clearance and saved action. Peak shift',delta)
    ad.action=old
    group=bpy.data.collections.new('More obstacles')
    s.collection.children.link(group)
    other=opts.obstacle.copy()
    group.objects.link(other)
    other.location.x+=.006
    opts.collection=group
    assert run(mode='PREVIEW')=={'FINISHED'}
    multi,clear=d.active(s,rig)
    print('Multi',d.alerts(multi,1),d.alerts(clear,1))
    assert len(d.alerts(multi,1))==4 and not d.alerts(clear,1)
    assert run(mode='APPLY')=={'FINISHED'}
    assert not d.alerts(d.active(s,rig)[0],1)
    print('PASS simultaneous two-box correction')
    opts.collection=None
    # Move the practice box only in memory and solve the other side.
    ad.action=old
    opts.obstacle.location=(-.13,-.32,1.08)
    opts.task='r'
    assert run(mode='PREVIEW')=={'FINISHED'}
    before,after=d.active(s,rig)
    assert {e[2] for e in d.alerts(before,1)}=={'hand_r / box','lowerarm_r / box'}
    assert not d.alerts(after,1)
    assert run(mode='APPLY')=={'FINISHED'}
    right,_=d.active(s,rig)
    assert d.matches(right,after) and d.outside(right)==0
    wrist='CTRL_arm_ik_r'
    delta=max((a.tips[wrist]-b.tips[wrist]).length for a,b in zip(before,right))
    assert 0<delta<=opts.hand_limit+.0005
    print('PASS right wrist clearance. Peak shift',delta)
    opts.task='BODY'
    assert run(mode='CLEAR')=={'FINISHED'} and not d._cache
    opts.obstacle=None
    assert run(mode='SCAN')=={'FINISHED'}
    assert not d.alerts(d.active(s,rig)[0],1)
    assert (d.closest(V((0,0,0)),V((1,0,0)),V((.5,-1,0)),V((.5,1,0)))[0]-V((.5,0,0))).length<1e-6
    a,b=d.box_pair(V((-2,2,0)),V((2,2,0)),V((-1,-1,-1)),V((1,1,1)))
    assert abs((a-b).length-1)<1e-6
    a,b=d.box_pair(V((-2,0,0)),V((2,0,0)),V((-1,-1,-1)),V((1,1,1)))
    assert (a-b).length<1e-6
    opts.radius=2
    s.frame_set(19)
    assert any('floor' not in key for key in d.detect(rig,opts,0))
    opts.self_hits=False
    hits=d.detect(rig,opts,.25)
    assert hits and all('floor' in k for k in hits)
    print('PASS self, floor and box collision checks')
    addon.unregister()
