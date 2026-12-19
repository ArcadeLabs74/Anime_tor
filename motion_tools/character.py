"""Original full-body practice rig. Coordinates in metres, facing -Y."""
from math import sin, cos, pi
import bpy
from mathutils import Vector as V

PALETTE = [
    ('Ceramic', (.72,.81,.86)), ('Graphite', (.032,.053,.079)),
    ('Lagoon', (.022,.37,.43)), ('Saffron', (1,.33,.042)),
    ('Glass', (.008,.025,.045)), ('Light', (.16,.94,.85))]


class Body:
    def __init__(self):
        self.vertices, self.faces, self.colors, self.groups = [], [], [], {}

    def loft(self, bone, color, origin, rows, direction=(0,0,1), n=24):
        # Rows give axial distance, two radii, and optional fore/aft offset.
        z = V(direction).normalized()
        x = V((0,1,0)).cross(z)
        if x.length < .01:
            x = V((1,0,0))
        x.normalize()
        y = z.cross(x)
        start = len(self.vertices)
        for j, row in enumerate(rows):
            h, w, d = row[:3]
            center = V(origin) + z*h + y*(row[3] if len(row)>3 else 0)
            base = len(self.vertices)
            for i in range(n):
                a = 2*pi*i/n
                self.vertices.append(center+x*(cos(a)*w)+y*(sin(a)*d))
                if j:
                    u,v = base+i,base+(i+1)%n
                    self.faces.append((u-n,v-n,v,u))
                    self.colors.append(color)
        self.faces.extend([tuple(reversed(range(start,start+n))),tuple(range(base,base+n))])
        self.colors.extend([color,color])
        self.groups.setdefault(bone,[]).extend(range(start,len(self.vertices)))

    def ball(self, bone, color, center, radii):
        a,b,c = radii
        self.loft(bone,color,center,[(c*sin(t),a*cos(t),b*cos(t))
                  for t in [(i-6)*.257 for i in range(13)]], n=20)

    def limb(self, bone, color, a, b, r, end):
        axis = V(b)-V(a)
        rows = [(axis.length*t,rad,rad*.97) for t,rad in
                ((.035,r*.58),(.09,r*.87),(.2,r),(.37,r*.985),(.7,end*1.14),
                 (.88,end),(.93,end*.87),(.96,end*.56))]
        self.loft(bone,color,a,rows,axis)

    def finish(self, collection, rig):
        mesh = bpy.data.meshes.new('Motion | Shell')
        mesh.from_pydata(self.vertices,[],self.faces)
        mesh.update()
        for name,col in PALETTE:
            mat = bpy.data.materials.new('Motion | '+name)
            mat.diffuse_color = (*col,1)
            mat.roughness = .28 if name=='Glass' else .53
            mesh.materials.append(mat)
        for poly, color in zip(mesh.polygons,self.colors):
            poly.material_index = color
            poly.use_smooth = len(poly.vertices)==4
        ob = bpy.data.objects.new('Motion | Mannequin',mesh)
        collection.objects.link(ob)
        ob.parent = rig
        for name, indices in self.groups.items():
            ob.vertex_groups.new(name=name).add(indices,1,'REPLACE')
        ob.modifiers.new('Full body','ARMATURE').object = rig
        return ob


def widget(kind):
    key='MT control · '+kind
    obj=bpy.data.objects.get(key)
    if obj and obj.get('motion_widget'):
        return obj
    vertices,edges=[],[]
    def loop(points):
        base=len(vertices)
        vertices.extend(points)
        edges.extend((base+i,base+(i+1)%len(points)) for i in range(len(points)))
    if kind=='shoe':
        loop([(-.085,-.025,0),(.085,-.025,0),(.095,.23,0),(.06,.29,0),(-.06,.29,0),(-.095,.23,0)])
    elif kind=='pole':
        for side in (-1,1):
            loop([(-1,0,0),(0,side,0),(1,0,0),(0,0,side)])
    else:
        for axis in (range(3) if kind=='sphere' else [1]):
            points=[]
            for i in range(40):
                a=2*pi*i/40
                p=[cos(a),sin(a)]
                p.insert(axis,0)
                points.append(p)
            loop(points)
    me=bpy.data.meshes.new(key)
    me.from_pydata(vertices,edges,[])
    obj=bpy.data.objects.new(key,me)
    obj['motion_widget']=True
    return obj


def build(ctx):
    collection=bpy.data.collections.new('Motion | Full Body')
    ctx.scene.collection.children.link(collection)
    arm=bpy.data.armatures.new('Motion | Biped')
    rig=bpy.data.objects.new('Motion | Full Body',arm)
    collection.objects.link(rig)
    rig.location=ctx.scene.cursor.location
    rig.show_in_front=True
    rig['motion_biped']=True
    arm.display_type='STICK'
    bpy.ops.object.select_all(action='DESELECT')
    rig.select_set(True)
    ctx.view_layer.objects.active=rig
    bpy.ops.object.mode_set(mode='EDIT')
    body=Body()
    sets={n:arm.collections.new(n) for n in ('Controls','Fingers','Skeleton','Helpers')}
    controls={}
    chains=[]
    def bone(name,a,b,parent=None,kind=None,size=.1,group=None):
        eb=arm.edit_bones.new(name)
        eb.head,eb.tail=a,b
        if parent:
            eb.parent=arm.edit_bones[parent]
        category=group or ('Controls' if kind else 'Skeleton')
        sets[category].assign(eb)
        if kind:
            controls[name]=(kind,size)
        return eb

    bone('Root',(0,0,0),(0,0,.12),kind='ring',size=.43)
    bone('Pelvis',(0,0,.94),(0,0,1.07),'Root','ring',.21)
    bone('Spine',(0,0,1.07),(0,0,1.26),'Pelvis','ring',.156)
    bone('Chest',(0,0,1.26),(0,0,1.49),'Spine','ring',.246)
    bone('Neck',(0,0,1.49),(0,0,1.585),'Chest','ring',.078)
    bone('Head',(0,0,1.585),(0,0,1.8),'Neck','ring',.134)
    body.loft('Pelvis',2,(0,0,0),[(.87,.075,.066),(.92,.149,.106),(.995,.163,.105),(1.065,.133,.09)])
    body.ball('Spine',1,(0,0,1.15),(.127,.088,.17))
    body.loft('Spine',0,(0,0,0),[(1.085,.128,.092),(1.16,.126,.093),(1.219,.151,.105)])
    body.loft('Chest',0,(0,0,0),[(1.225,.148,.101),(1.30,.177,.115),(1.399,.203,.128),
                                    (1.45,.186,.104),(1.49,.096,.076)])
    body.ball('Chest',2,(0,-.119,1.38),(.054,.014,.053))
    body.ball('Chest',5,(0,-.133,1.38),(.029,.007,.029))
    body.ball('Neck',1,(0,0,1.53),(.055,.055,.092))
    body.loft('Head',0,(0,0,0),[(1.555,.043,.058,-.035),(1.59,.079,.09,-.021),
              (1.68,.104,.112),(1.74,.095,.103),(1.784,.061,.072),(1.80,.02,.026)])
    body.ball('Head',4,(0,-.066,1.68),(.099,.072,.064))
    body.ball('Head',5,(0,-.136,1.685),(.052,.005,.006))
    for sx,side in [(1,'.L'),(-1,'.R')]:
        def add(label,a,b,parent,kind=None,size=.1,group=None):
            return bone(label+side,a,b,parent if parent in ('Chest','Root','Pelvis') else parent+side,kind,size,group)
        hip=(sx*.103,0,.95)
        knee=(sx*.153,-.122,.525)
        ankle=(sx*.18,0,.101)
        heel=(sx*.18,.065,0)
        toe=(sx*.18,-.205,0)
        shoulder=(sx*.217,0,1.423)
        elbow=(sx*.355,.045,1.165)
        wrist=(sx*.424,-.113,.962)
        palm=(sx*.445,-.157,.877)
        add('Clavicle',(sx*.045,0,1.445),shoulder,'Chest','sphere',.038)
        body.limb('Clavicle'+side,1,(sx*.09,0,1.42),shoulder,.047,.048)
        for upper,lower,target,pole,a,b,c,parent,r0,r1,r2 in [
          ('Thigh','Shin','Ankle','Knee',hip,knee,ankle,'Pelvis',.093,.065,.044),
          ('Upper arm','Forearm','Hand IK','Elbow',shoulder,elbow,wrist,'Clavicle',.063,.046,.032)]:
            axis=V(c)-V(a)
            bend=V(b)-V(a)-(V(b)-V(a)).project(axis)
            pole_pos=V(b)+bend.normalized()*(.31 if pole=='Knee' else .23)
            first=add(upper,a,b,parent)
            first.align_roll(bend.cross(V(b)-V(a)))
            second=add(lower,b,c,upper)
            second.use_connect=True
            add(pole,pole_pos,pole_pos+V((0,0,.09)),'Root','pole',.035)
            chains.append((lower+side,target+side,pole+side,V(b)))
            body.ball(upper+side,1,a,(r0*.94,)*3)
            body.limb(upper+side,0,a,b,r0,r1)
            body.ball(lower+side,1,b,(r1,)*3)
            body.limb(lower+side,2,b,c,r1*1.06,r2)
            body.ball(lower+side,1,c,(r2,)*3)
        add('Foot IK',heel,toe,'Root','shoe',1)
        add('Ankle',ankle,(sx*.18,-.12,.101),'Foot IK',group='Helpers')
        add('Foot',ankle,(sx*.18,-.124,.101),'Shin')
        add('Toes',(sx*.18,-.124,.101),(sx*.18,-.205,.101),'Foot','ring',.052)
        for part,cy,depth,h in [('Foot',-.029,.101,.127),('Toes',-.162,.047,.075)]:
            origin=(sx*.18,cy,0)
            body.loft(part+side,1,origin,[(0,.058,depth*.95),(.022,.063,depth),(.033,.062,depth)])
            body.loft(part+side,0,origin,[(.03,.062,depth),(.064,.058,depth*.95),(h,.044,depth*.65)])
        add('Hand IK',wrist,palm,'Root','sphere',.084)
        add('Hand',wrist,palm,'Forearm')
        body.ball('Hand'+side,1,(V(wrist)+V(palm))*.5,(.032,.052,.061))
        for idx,label in enumerate(('Thumb','Index','Middle','Ring','Little')):
            base=V(palm)+V((0,(idx-2.5)*.021,0))
            if idx==0:
                base=V(wrist)+V((-sx*.012,-.054,-.031))
            length=(.022,.027,.03,.027,.022)[idx]
            parent='Hand'
            for j in range(3):
                end=base+V((sx*(.004-j*.005),-.014 if idx==0 else -.006,length*-.92))
                name=f'{label}.{j+1:02d}'
                add(name,base,end,parent,group='Fingers')
                body.limb(name+side,0,base,end,.009,.008)
                body.ball(name+side,1,base,(.008,)*3)
                parent,base=name,end
    bpy.ops.object.mode_set(mode='POSE')
    pb=rig.pose.bones
    for lower,target,pole,rest in chains:
        con=pb[lower].constraints.new('IK')
        con.target=con.pole_target=rig
        con.subtarget,con.pole_subtarget=target,pole
        con.chain_count=2
        con.use_stretch=False
        # Calibrate pole angle from measured rest bend around the chain axis.
        ctx.view_layer.update()
        start=pb[lower].parent.head.copy()
        axis=(pb[lower].tail-start).normalized()
        def projected(v):
            v=v-start
            return v-v.project(axis)
        current,goal=projected(pb[lower].head),projected(rest)
        angle=current.angle(goal,0)
        def error(value):
            con.pole_angle=value
            ctx.view_layer.update()
            return (pb[lower].head-rest).length
        con.pole_angle=min((0.,angle,-angle),key=error)
    for side in ('.L','.R'):
        for part in ('Foot','Hand'):
            con=pb[part+side].constraints.new('COPY_ROTATION')
            con.target,con.subtarget=rig,part+' IK'+side
    for bone_data in arm.bones:
        bone_data.use_deform=bone_data.name in body.groups
    for name,(kind,size) in controls.items():
        control=pb[name]
        control.custom_shape=widget(kind)
        control.use_custom_shape_bone_size=False
        control.custom_shape_scale_xyz=(size,)*3
        control.custom_shape_wire_width=2.2
        control.rotation_mode='XYZ'
        control.color.palette='CUSTOM'
        cc=control.color.custom
        cc.normal=(.15,.83,1) if name.endswith('.L') else ((1,.42,.12) if name.endswith('.R') else (.43,1,.61))
        cc.select=(1,.95,.28)
        cc.active=(1,1,1)
    for category in ('Skeleton','Helpers','Fingers'):
        sets[category].is_visible=False
    body.finish(collection,rig)
    for b in pb:
        b.select=False
    arm.bones.active=arm.bones['Foot IK.L']
    pb["Foot IK.L"].select=True
    ctx.view_layer.update()
    return rig


class MOTION_OT_character(bpy.types.Operator):
    bl_idname='motion_tools.character'
    bl_label='Add Full Body'
    bl_description='Create a poseable mannequin at the 3D cursor with hand and foot IK'
    bl_options={'UNDO'}

    @classmethod
    def poll(cls,ctx):
        return ctx.mode=='OBJECT'

    def execute(self,ctx):
        build(ctx)
        return {'FINISHED'}


class MOTION_OT_key_body(bpy.types.Operator):
    bl_idname='motion_tools.key_body'
    bl_label='Key Full Pose'
    bl_description='Key all main controls and finger rotations at the current frame'
    bl_options={'UNDO'}

    @classmethod
    def poll(cls,ctx):
        return ctx.mode=='POSE' and ctx.object and ctx.object.get('motion_biped',False)

    def execute(self,ctx):
        rig=ctx.object
        count=0
        for ctrl in rig.pose.bones:
            groups={group.name for group in ctrl.bone.collections}
            if not groups.intersection({'Controls','Fingers'}):
                continue
            rotation={'QUATERNION':'rotation_quaternion','AXIS_ANGLE':'rotation_axis_angle'}.get(
                ctrl.rotation_mode,'rotation_euler')
            props=('location',rotation,'scale') if 'Controls' in groups else (rotation,)
            for prop in props:
                ctrl.keyframe_insert(data_path=prop,group=ctrl.name)
            count+=1
        self.report({'INFO'},f'Keyed {count} controls and finger joints')
        return {'FINISHED'}


class MOTION_PT_character(bpy.types.Panel):
    bl_label='Full Body'
    bl_idname='MOTION_PT_character'
    bl_space_type='VIEW_3D'
    bl_region_type='UI'
    bl_category='Motion Tools'
    bl_order=0

    def draw(self,ctx):
        layout=self.layout
        obj=ctx.object
        from .ghost import is_zero, zero_panel
        if obj and obj.type=="ARMATURE" and ctx.mode in ("POSE","OBJECT") and is_zero(obj):
            zero_panel(layout,obj)
            return
        if ctx.mode=='OBJECT':
            layout.operator('motion_tools.character',icon='ARMATURE_DATA')
        if obj and obj.type=='ARMATURE' and obj.get('motion_biped'):
            layout.label(text='G to move IK   ·   R to rotate')
            if ctx.mode=='POSE':
                layout.operator('motion_tools.key_body',icon='KEY_HLT')
            for key in ('Controls','Skeleton','Fingers'):
                group=obj.data.collections.get(key)
                if group:
                    layout.prop(group,'is_visible',text=key,toggle=True)
        elif ctx.mode!='OBJECT':
            layout.label(text='Switch to Object Mode to add a rig')


classes=(MOTION_OT_character,MOTION_OT_key_body,MOTION_PT_character)
