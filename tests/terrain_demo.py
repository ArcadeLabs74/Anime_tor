"""Build a walk over two steps and an incline from the Zero Point demo."""
from pathlib import Path
import sys,bpy,math
from mathutils import Vector as V
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
import motion_tools as addon
from motion_tools import terrain as t
addon.register()
c=bpy.context
s=c.scene
r=c.object
ad=r.animation_data
assert ad.action.name=='Lean | Balanced'
s.frame_set(1)
ad.action=ad.action.copy()
ad.action.name='Walk | Flat'
for fc in ad.action.layers[0].strips[0].channelbag(ad.action_slot).fcurves:
    value=fc.evaluate(1)
    fc.keyframe_points.clear()
    fc.keyframe_points.insert(1,value)
    fc.update()
s.mt_dynamics.obstacle=None
bpy.data.objects.remove(bpy.data.objects['Practice obstacle'],do_unlink=True)
verts=[]
faces=[]
for a,b,h,k in [(-.65,.30,0,0),(.30,.70,.055,.055),(.70,1.1,.11,.11),(1.1,2.4,.11,.24)]:
    i=len(verts)
    verts.extend([(x,-y,z) for z0,z1 in [(h,k),(-.1,-.1)] for x,y,z in [(-.6,a,z0),(-.6,b,z1),(.6,b,z1),(.6,a,z0)]])
    faces.extend([[i+j for j in face] for face in [(0,1,2,3),(7,6,5,4),(0,4,5,1),(1,5,6,2),(2,6,7,3),(3,7,4,0)]])
mesh=bpy.data.meshes.new('Treads')
mesh.from_pydata(verts,[],faces)
obj=bpy.data.objects.new('Steps and incline',mesh)
s.collection.objects.link(obj)
s.mt_terrain.mesh=obj
s.mt_physics.show=False
s.frame_end=s.mt_physics.end=65
s.timeline_markers.clear()
pb=r.pose.bones
def key(name,xyz,f):
    b=pb[name]
    b.location=b.bone.matrix_local.to_3x3().inverted()@(V(xyz)-b.bone.head_local)
    b.keyframe_insert(data_path='location',frame=f,group=name)
for f in range(1,66):
    phase=(f-1)/16
    step=min(3,int(phase))
    u=phase-step
    blend=u*u*(3-2*u)
    advance=.4*(step+blend)
    for side,sign in [('l',1),('r',-1)]:
        active=side=='lr'[step%2]
        y=.4*max(0,step-1) if active else .4*step
        if active:
            y+=(.4*(step+1)-y)*blend
        z=.105+(.145*math.sin(math.pi*u) if active else 0)
        key('CTRL_leg_ik_'+side,(sign*.105,-.025-y,z),f)
        key('CTRL_arm_ik_'+side,(sign*.30,-.18-advance+sign*.10*math.sin(phase*math.pi),1.17),f)
    key('CTRL_COG',(-.045*math.sin(math.pi*phase),-.04-advance,.825+.02*math.sin(math.pi*u)),f)
for i,title in enumerate(['Start','Step one','Step two','Slope','Finish']):
    s.timeline_markers.new(title,frame=1+16*i)
s.frame_set(32)
print('Fit',t.solve(c,r,True),flush=True)
ad.action.name='Walk | Grounded'
for area in c.screen.areas:
    if area.type=='VIEW_3D':
        sp=area.spaces.active
        sp.region_3d.view_location=(0,-.89,.82)
        sp.region_3d.view_rotation=V((-4,2,-1.2)).to_track_quat('-Z','Y')
        sp.region_3d.view_distance=3.3
        sp.overlay.show_bones=False
        sp.overlay.show_floor=False
        sp.shading.show_cavity=True
        sp.shading.cavity_type="BOTH"
c.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(root/'Zero-Point-Terrain.blend'))
addon.unregister()
