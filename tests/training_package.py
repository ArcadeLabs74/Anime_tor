"""Check approval, BVH to FBX transfer and template protection in Blender."""
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import sys,bpy,json
root=Path(__file__).resolve().parents[1]
with TemporaryDirectory() as tmp:
    with ZipFile(root/'motion_tools-0.19.0.zip') as archive:
        archive.extractall(Path(tmp)/'motion_tools')
    sys.path.insert(0,tmp)
    import motion_tools as addon
    from motion_tools import training as tr,mocap
    addon.register()
    ctx=bpy.context
    rig=ctx.object
    ad=rig.animation_data
    s=ctx.scene
    ad.action=bpy.data.actions['Walk | Flat']
    s.frame_set(1)
    op=bpy.ops.motion_tools.training
    assert bpy.ops.motion_tools.select_control(target='CTRL_arm_ik_l')=={'FINISHED'}
    assert op(mode='START')=={'FINISHED'}
    assert op(mode='CANCEL')=={'FINISHED'} and not tr.pending and tr.TEXT not in bpy.data.texts
    assert op(mode='START')=={'FINISHED'}
    s.frame_set(2)
    try:
        op(mode='SAVE')
        raise AssertionError('wrong frame accepted')
    except RuntimeError as exc:
        assert 'captured frame' in str(exc)
    s.frame_set(1)
    assert bpy.ops.motion_tools.auto_pose(delta=(.01,-.032,.04))=={'FINISHED'}
    assert op(mode='SAVE')=={'FINISHED'}
    row=json.loads(bpy.data.texts[tr.TEXT].as_string())['row']
    assert len(row)==37 and not tr.pending
    import runpy
    argv=sys.argv
    try:
        dest=Path(tmp)/'approved.jsonl'
        sys.argv=['export_approved.py',str(dest)]
        runpy.run_path(str(root/'tests/export_approved.py'),run_name='__main__')
        assert json.loads(dest.read_text())['row']==row
    finally:
        sys.argv=argv
    print('PASS approved only, cancellation and frame check',flush=True)
    ad.action=bpy.data.actions['Walk | Flat']
    original=ad.action
    bpy.ops.object.mode_set(mode='OBJECT')
    source=mocap.import_file(sys.argv[-1])
    bpy.ops.object.select_all(action='DESELECT')
    source.select_set(True)
    ctx.view_layer.objects.active=source
    path=str(Path(tmp)/'motion.fbx')
    s.frame_start=1
    s.frame_end=28
    assert bpy.ops.export_scene.fbx(filepath=path,use_selection=True,add_leaf_bones=False,
        bake_anim_use_all_actions=False,bake_anim_use_nla_strips=False)=={'FINISHED'}
    fbx=mocap.import_file(path)
    ctx.view_layer.objects.active=rig
    rig.select_set(True)
    targets=[]
    for src in (source,fbx):
        ad.action=original
        s.mt_training_source=src
        s.frame_set(1)
        assert op(mode='TRANSFER')=={'FINISHED'}
        assert ad.action!=original and original.use_fake_user
        points=[]
        for f in [1,15,25]:
            s.frame_set(f)
            p=rig.pose.bones
            points.append(p['lowerarm_l'].tail.copy())
            for k,(_,low) in tr.LIMBS.items():
                assert (p[low].tail-p[k].head).length<.0005
        assert (points[-1]-points[0]).length>.02
        targets.append(points)
    error=max((a-b).length for a,b in zip(*targets))
    print('FBX roundtrip error',error,flush=True)
    assert error<.025
    assert (s.frame_current==25)
    print('PASS BVH and FBX mapping and retarget',flush=True)
    addon.unregister()
