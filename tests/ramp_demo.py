"""Create an editable double jump on a 2.4% incline from the flat draft."""
import bpy,sys
from pathlib import Path
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
import motion_tools as addon
addon.register()
c=bpy.context
r=c.object
ad=r.animation_data
assert ad.action.name=='Double jump | Corrected'
ad.action=bpy.data.actions['Double jump | Draft']
mesh=bpy.data.meshes.new('Ramp')
mesh.from_pydata([(-2,-5,.12),(2,-5,.12),(2,2,-.048),(-2,2,-.048)],[],[(0,1,2,3)])
ground=bpy.data.objects.new('Ramp',mesh)
c.scene.collection.objects.link(ground)
c.scene.mt_terrain.mesh=ground
c.scene.mt_terrain.distance=2
r.mt_advanced.terrain=True
op=bpy.ops.motion_tools.advanced
assert op(mode='PREVIEW')=={'FINISHED'}
print(r.mt_advanced.summary)
assert op(mode='KEEP')=={'FINISHED'}
ad.action.name='Double jump | Ramp'
c.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(root/'Zero-Point-Ramp.blend'))
addon.unregister()
