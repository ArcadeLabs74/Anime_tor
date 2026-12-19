"""Convert the verified CMU joint tracks to editable Zero Point actions."""
import sys,math,json,bpy,numpy as np
from mathutils import Quaternion as Q,Vector as V,Matrix
from pathlib import Path
base=Path(__file__).resolve().parent
root=base.parent
sys.path.insert(0,str(root))
from motion_tools import physics as ph, joints
import motion_tools
assert bpy.app.background
motion_tools.register()
c=bpy.context
bpy.ops.wm.open_mainfile(filepath=str(root/'Zero-Point-Run.blend'))
s=c.scene
r=c.object
ad=r.animation_data
pb=r.pose.bones
template=ad.action
slot=ad.action_slot
s.frame_set(1)
s.timeline_markers.clear()
up=V((0,0,1))
front=V((0,-1,0))
x=V((1,0,0))
sides=[('l','Left',1),('r','Right',-1)]
def axes(side,z):
    z=z.normalized()
    return Matrix((side.normalized(),z.cross(side).normalized(),z)).transposed().to_quaternion()
def torso(left,right,z):
    return axes(z.cross((left-right).cross(z)),z)
def transfer(k,desc):
    a=np.load(base/'tracks'/(k+'.npz'),allow_pickle=False)
    assert str(a['source'])==sources[k]['sha256']
    frames=[dict(zip(a['names'],map(V,row))) for row in a['xyz']]
    src=frames[0]
    length=pb['thigh_l'].length+pb['calf_l'].length
    scale=length/((src['LeftUpLeg']-src['LeftLeg']).length+(src['LeftLeg']-src['LeftFoot']).length)
    lateral=sum((f['LeftUpLeg']-f['RightUpLeg'] for f in frames[:10]),V())
    if k.startswith('02_0') and k!='02_04':
        lateral=up.cross(frames[-1]['Hips']-src['Hips'])
    orient=Q(up,-math.atan2(lateral.y,lateral.x))
    origin=src['Hips'].copy()
    origin.z=0
    for f in frames:
        for name in f:
            f[name]=orient@((f[name]-origin)*scale)
    floor=np.percentile([f[word+'Foot'].z for f in frames for _,word,_ in sides],3)
    rest={b.name:b.bone.matrix_local.to_quaternion() for b in pb}
    action=template.copy()
    action.name='CMU '+k+' | '+desc
    action.use_fake_user=True
    ad.action=action
    ad.action_slot=next(t for t in action.slots if t.identifier==slot.identifier)
    for fc in action.layers[0].strips[0].channelbag(ad.action_slot).fcurves:
        value=fc.evaluate(1)
        fc.keyframe_points.clear()
        fc.keyframe_points.insert(1,value)
        fc.update()
    s.frame_set(1)
    curves={}
    def put(name,prop,v):
        key=(name,prop)
        arr=curves.setdefault(key,[])
        if prop=='rotation_quaternion' and arr:
            v.make_compatible(arr[-1])
        arr.append(v.copy())
        setattr(pb[name],prop,v)
    def rotate(name,q):
        put(name,'rotation_quaternion',rest[name].inverted()@q@rest[name])
    def place(name,pos):
        put(name,'location',rest[name].inverted()@(pos-pb[name].bone.head_local))
    if k in ('02_01','02_03'):
        for side,word,sign in sides:
            for finger in ['index','middle','ring','pinky']:
                for i,angle in enumerate((18,28,15) if k=='02_01' else (37,54,32),1):
                    name=f'{finger}_0{i}_{side}'
                    if name not in pb:
                        continue
                    bone=pb[name]
                    bone.rotation_quaternion=rest[name].inverted()@Q(V((0,sign,0)),math.radians(angle))@rest[name]
                    bone.keyframe_insert(data_path='rotation_quaternion',frame=1,group=name)
    for f in frames:
        hips=(f['LeftUpLeg']+f['RightUpLeg'])*.5
        shoulders=(f['LeftArm']+f['RightArm'])*.5
        side=f['LeftUpLeg']-f['RightUpLeg']
        pelvis=axes(side,side.cross(up).cross(side))
        chest=torso(f['LeftArm'],f['RightArm'],shoulders-hips)
        if k in ('02_01','02_03'):
            # Compensate for the different neutral shoulder-to-hip offsets.
            chest=Q(pelvis@x,.22)@chest
        rotate('CTRL_COG',pelvis)
        rotate('spine_01',pelvis.inverted()@chest)
        rotate('spine_03',Q())
        rotate('neck_01',chest.inverted()@chest.slerp(pelvis,.55))
        center=hips+pelvis@V((0,0,.066))
        center.z+=.105-floor
        for side,word,sign in sides:
            foot=f[word+'Foot']
            toe=f[word+'ToeBase']-foot
            yaw=math.atan2(toe.x,-toe.y)
            pitch=max(-.55,min(1.28,-math.atan2(toe.z,toe.xy.length)-.17))
            # Limit extreme toe-down rotation when a lifted foot folds into the calf.
            if k=='49_18':
                pitch=min(pitch,.85)
            q=Q(up,yaw)@Q(x,pitch)
            key='CTRL_leg_ik_'+side
            rotate(key,q)
            b=pb['foot_'+side].bone
            heel=V((0,.045,-b.head_local.z))
            tip=pb['ball_'+side].bone.head_local-b.head_local+V((0,-.074,-pb['ball_'+side].bone.head_local.z))
            minimum=-min((q@heel).z,(q@tip).z)
            goal=foot.copy()
            goal.z=max(minimum,foot.z-floor+.105-.022)
            if goal.z-minimum<.025:
                goal.z=minimum
            hip=pelvis@(pb['thigh_'+side].bone.head_local-pb['CTRL_COG'].bone.head_local)
            center.z=min(center.z,goal.z-hip.z+math.sqrt(max(.01,(length*.998)**2-(goal-center-hip).xy.length_squared)))
            place(key,goal)
            place('CTRL_leg_pole_'+side,f[word+'Leg']+pelvis@front*.65)
        place('CTRL_COG',center)
        c.view_layer.update()
        for side,word,sign in sides:
            shoulder,elbow,wrist=[f[word+n] for n in ('Arm','ForeArm','Hand')]
            u=(elbow-shoulder).normalized()
            v=(wrist-elbow).normalized()
            upper=pb['upperarm_'+side]
            goal=upper.head+upper.length*u+pb['lowerarm_'+side].length*v
            name='CTRL_arm_ik_'+side
            place(name,goal)
            bend=(u-v).normalized()
            pole=bend if (u-v).length>.08 else chest@V((sign*.25,1,0))
            if k=='13_10':
                # At overhead extension the short elbow bisector becomes unstable.
                axis=(goal-upper.head).normalized()
                guide=pelvis@V((sign*.65,.8,-.45))
                guide-=axis*guide.dot(axis)
                if guide.length>.05:
                    pole=pole.lerp(guide.normalized(),.7).normalized()
            place('CTRL_arm_pole_'+side,upper.head+u*upper.length+pole*.55)
            thumb=v.cross(chest@x).normalized()
            rotate(name,axes(v*sign,(v*sign).cross(-thumb)))
    for (bone,prop),samples in curves.items():
        assert len(samples)==len(frames)
        for i in range(len(samples[0])):
            fc=action.fcurve_ensure_for_datablock(r,pb[bone].path_from_id(prop),index=i)
            fc.keyframe_points.clear()
            fc.keyframe_points.add(len(samples))
            for t,(p,v) in enumerate(zip(fc.keyframe_points,samples),1):
                p.co=t,v[i]
                p.interpolation='LINEAR'
            fc.update()
    action.update_tag()
    r.update_tag()
    state=None
    warnings=[]
    heights=[]
    for t in range(1,len(frames)+1):
        s.frame_set(t)
        ev=r.evaluated_get(c.evaluated_depsgraph_get())
        heights.append(min(p.z for _,p in ph.soles(ev,s.mt_physics)))
        try:
            state=joints.check(ev,state,wrists=True,follow_heading=True)
        except ValueError as e:
            warnings.append((t,str(e)))
            state=None
    print('TAKE',k,len(frames),min(heights),len(warnings),warnings[:2],flush=True)
    action['cmu_id']=k
    action['review_frames']=len(warnings)
    return dict(name=action.name,frames=len(frames),min_sole=min(heights),warnings=warnings)
sources=json.loads((base/'sources.json').read_text())
report={}
for k in sources:
    report[k]=transfer(k,sources[k]['description'])
(base/'report.json').write_text(json.dumps(report,indent=2)+'\n')
c.preferences.filepaths.save_version=0
for k,filename in [('02_01','Library')]:
    ad.action=bpy.data.actions[report[k]['name']]
    s.frame_start=s.mt_physics.start=1
    s.frame_end=s.mt_physics.end=report[k]['frames']
    s.frame_set(s.frame_end//2)
    for area in c.screen.areas:
        if area.type=='VIEW_3D':
            sp=area.spaces.active
            sp.region_3d.view_location=(0,-1.64,1)
            sp.region_3d.view_distance=4.3
            sp.region_3d.view_rotation=V((5,-1,-.7)).to_track_quat('-Z','Y')
            sp.overlay.show_bones=False
            sp.show_region_ui=False
    bpy.ops.wm.save_as_mainfile(compress=True,filepath=str(root/f'Zero-Point-CMU-{filename}-017.blend'))
