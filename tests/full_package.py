"""Exercise the shipped rig builder and reopen the animation with the archive."""
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import bpy,sys
root=Path(__file__).resolve().parents[1]
with TemporaryDirectory() as temp:
    with ZipFile(root/'motion_tools-0.21.0.zip') as z:
        z.extractall(Path(temp)/'motion_tools')
    sys.path.insert(0,temp)
    import motion_tools
    motion_tools.register()
    c=bpy.context
    c.scene.cursor.location=(2,0,0)
    assert bpy.ops.motion_tools.character()=={'FINISHED'}
    rig=c.object
    assert rig.location.x==2 and c.mode=='POSE'
    assert rig.children[0].modifiers[0].object==rig
    assert len(rig.children[0].data.vertices)>10000
    assert bpy.ops.motion_tools.key_body()=={'FINISHED'}
    assert rig.animation_data.action
    c.scene.frame_set(15)
    c.active_pose_bone.location.x+=.04
    assert bpy.ops.motion_tools.key_body()=={'FINISHED'}
    c.scene.frame_set(1)
    assert abs(c.active_pose_bone.location.x)<1e-6
    c.scene.frame_set(15)
    assert abs(c.active_pose_bone.location.x-.04)<1e-6
    print('PASS new rig, cursor, geometry and full pose keying')
    bpy.ops.wm.open_mainfile(filepath=str(root/'Full-Body.blend'))
    assert c.active_pose_bone.name=='Foot IK.L'
    assert len([p for p in c.object.pose.bones if p.custom_shape])==18
    assert bpy.ops.motion_tools.path(command='BUILD')=={'FINISHED'}
    assert bpy.ops.motion_tools.scan()=={'FINISHED'}
    spans=[(i.start,i.end) for i in c.active_pose_bone.motion_contact.spans]
    assert spans
    print('PASS animated rig, saved shapes, trajectory and contact scan',spans)
    motion_tools.unregister()
