"""Run in background after open_demo.py -- --bones. Use --live to test a Cascadeur solve."""
import sys
import bpy
from motion_tools import detail_pose as detail
assert bpy.app.background
ctx=bpy.context
rig=ctx.object
area=next(a for a in ctx.screen.areas if a.type=='VIEW_3D')
with ctx.temp_override(area=area):
    assert len(ctx.visible_pose_bones)==len(rig.pose.bones)==79
    for b in rig.pose.bones:
        assert bpy.ops.motion_tools.select_control(target=b.name)=={'FINISHED'}
        assert ctx.active_pose_bone.name==b.name
    mesh=bpy.data.objects['Alpha_Surface']
    def vertex(index):
        return mesh.evaluated_get(ctx.evaluated_depsgraph_get()).data.vertices[index].co.copy()
    for side in 'lr':
        assert bpy.ops.motion_tools.pose_view(focus=side)=={'FINISHED'}
        for name in detail.fingers(side):
            assert bpy.ops.motion_tools.select_control(target=name)=={'FINISHED'}
            b=ctx.active_pose_bone
            old=b.rotation_quaternion.copy()
            group=mesh.vertex_groups[name].index
            verts=[v.index for v in mesh.data.vertices if any(g.group==group and g.weight>.25 for g in v.groups)]
            assert verts, name
            sample=verts[::max(1,len(verts)//8)]
            before=[vertex(i) for i in sample]
            assert bpy.ops.motion_tools.joint_step(axis=0)=={'FINISHED'}
            assert max((vertex(i)-v).length for i,v in zip(sample,before))>1e-6, name
            assert old.rotation_difference(b.rotation_quaternion).angle>.01
            assert bpy.ops.motion_tools.joint_step(axis=0,reverse=True)=={'FINISHED'}
    assert bpy.ops.motion_tools.pose_view(focus='BODY')=={'FINISHED'}
    bpy.ops.motion_tools.select_control(target='index_02_r')
    bpy.ops.motion_tools.joint_step(axis=2)
    expected=ctx.active_pose_bone.rotation_quaternion.copy()
    assert bpy.ops.motion_tools.key_joints()=={'FINISHED'}
    ctx.scene.frame_set(15)
    ctx.scene.frame_set(13)
    def verify():
        assert expected.rotation_difference(rig.pose.bones['index_02_r'].rotation_quaternion).angle < .001
    verify()
    print('79 selectable bones, 30 finger rotations and key playback passed',flush=True)
    if '--live' in sys.argv:
        for op in ('REACH','LIVE','DISCARD'):
            assert bpy.ops.motion_tools.multi_pose(operation=op)=={'FINISHED'}
            verify()
        print('Keyed finger retained during live solve and discard',flush=True)
