"""Test a clean import of the built archive against the saved practice scene."""
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import sys
import bpy
root = Path(__file__).resolve().parents[1]
with TemporaryDirectory() as folder:
    with ZipFile(root/'motion_tools-0.19.0.zip') as package:
        package.extractall(Path(folder)/'motion_tools')
    sys.path.insert(0,folder)
    import motion_tools
    motion_tools.register()
    bpy.ops.wm.open_mainfile(filepath=str(root/'Footwork.blend'))
    c = bpy.context
    assert c.mode=='POSE' and c.active_pose_bone.name=='Foot IK'
    c.scene.motion_path_settings.part='BOTH'
    assert bpy.ops.motion_tools.path(command='BUILD')=={'FINISHED'}
    assert bpy.ops.motion_tools.path(command='PIN')=={'FINISHED'}
    assert bpy.ops.motion_tools.scan()=={'FINISHED'}
    plants = [(r.start,r.end,r.pivot) for r in c.active_pose_bone.motion_contact.spans]
    assert plants==[(8,24,'HEEL'),(36,52,'TOE')], plants
    assert bpy.ops.motion_tools.apply_contacts()=={'FINISHED'}
    assert bpy.ops.motion_tools.path(command='BUILD')=={'FINISHED'}
    peak=motion_tools.trajectory._cache[c.scene.session_uid]['peak']
    assert abs(peak[0]-.2)<1e-5 and peak[1] in (24,52),peak
    assert bpy.ops.motion_tools.path(command='PEAK')=={'FINISHED'}
    assert c.scene.frame_current==peak[1]
    print('PASS packaged trajectory peak',peak)
    for start,end,pivot in plants:
        for f in range(start,end+1):
            c.scene.frame_set(f)
            ob = bpy.data.objects['Contact patch' if pivot=='HEEL' else 'Contact patch.001']
            if f==start:
                pos = ob.matrix_world.translation.copy()
            assert (ob.matrix_world.translation-pos).length < .00001
    print('PASS archived add-on and reopened practice scene, both contact patches')
    motion_tools.unregister()
