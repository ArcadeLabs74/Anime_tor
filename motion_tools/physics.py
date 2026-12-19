"""Zero Point mass, static support and ballistic root-motion tools."""
from math import isfinite
from dataclasses import dataclass
from itertools import groupby
import bpy
from bpy.app.handlers import persistent
from bpy.props import BoolProperty, FloatProperty, IntProperty, EnumProperty
from mathutils import Vector as V
from .ghost import is_zero, rig_for
from .lock import validate, bake
from .trajectory import redraw

# Relative artistic weights. Paired entries count once per side.
PARTS = dict(trunk=50, head=8, upperarm=3, lowerarm=2, hand=1, thigh=10, calf=4, foot=1)
_cache = {}
_handles = []
CYAN=(.03,.83,1.,1.)
GOLD=(1.,.65,.06,1.)
RED=(1.,.14,.09,1.)
GREEN=(.15,1.,.48,1.)
WHITE=(1.,1.,1.,1.)


def supported(rig):
    if not is_zero(rig):
        return False
    names=['root','pelvis','spine_03','neck_01','head']
    names += [part+'_'+s for s in 'lr' for part in (*list(PARTS)[2:],'ball')]
    return all(name in rig.pose.bones for name in names)


def mass(rig,cfg):
    pb=rig.pose.bones
    world=rig.matrix_world
    parts=[('trunk',world @ pb['pelvis'].head.lerp(pb['spine_03'].tail,.52)),
           ('head',world @ pb['neck_01'].head.lerp(pb['head'].tail,.55))]
    for side in ('_l','_r'):
        for part in list(PARTS)[2:]:
            bone=pb[part+side]
            end=pb['ball'+side].tail if part=='foot' else bone.tail
            parts.append((part,world @ bone.head.lerp(end,.5)))
    total=sum(getattr(cfg,key) for key,_ in parts)
    center=sum((p*getattr(cfg,k) for k,p in parts),V())/total
    return center,[p for _,p in parts]


def soles(rig,cfg):
    # Zero Point stands on Z=0 in rest armature space. Transform contact
    # samples with each segment, including independent toe flexion.
    for side in ('l','r'):
        for part,along in [('foot',-.045),('foot',.105),('ball',.074)]:
            bone=rig.pose.bones[part+'_'+side]
            transform=rig.matrix_world @ bone.matrix @ bone.bone.matrix_local.inverted()
            origin=bone.bone.head_local
            for sign in (-1,1):
                yield side,transform @ V((origin.x+sign*cfg.width*.5,origin.y-along,0))


def hull(points):
    xy=sorted(set((p.x,p.y) for p in points))
    if len(xy)<3:
        return [V(p) for p in xy]
    def half(seq):
        chain=[]
        for p in seq:
            while len(chain)>=2:
                a,b=chain[-2:]
                if (b[0]-a[0])*(p[1]-a[1])>(b[1]-a[1])*(p[0]-a[0]):
                    break
                chain.pop()
            chain.append(p)
        return chain[:-1]
    return [V(p) for p in half(xy)+half(reversed(xy))]


def margin(poly,point):
    if len(poly)<3:
        return None
    inside=True
    distance=float('inf')
    for a,b in zip(poly,poly[1:]+poly[:1]):
        edge,rel=b-a,point-a
        if edge.x*rel.y-edge.y*rel.x < 0:
            inside=False
        t=max(0,min(1,rel.dot(edge)/edge.length_squared))
        distance=min(distance,(rel-edge*t).length)
    return distance if inside else -distance


@dataclass
class Sample:
    center: V
    parts: list
    polygon: list
    feet: str
    state: str
    clearance: float
    margin: object


def analyze(rig,cfg,ground=None):
    center,parts=mass(rig,cfg)
    sites=list(soles(rig,cfg))
    gaps=[p.z-(ground.hit(p)[0] if ground else cfg.floor) for _,p in sites]
    active=[site for site,gap in zip(sites,gaps) if abs(gap)<=cfg.tolerance]
    feet=' + '.join(sorted({s.upper() for s,_ in active}))
    polygon=hull([p for _,p in active])
    clearance=min(gaps)
    m=margin(polygon,center.xy)
    if clearance < -cfg.tolerance:
        state='Below floor'
    elif not active:
        state='No contact'
    elif m is None:
        state='Narrow contact'
    else:
        state='Inside support' if m>=0 else 'Outside support'
    return Sample(center,parts,polygon,feet,state,clearance,m)


def flight(a,b,seconds,g,u):
    return a.lerp(b,u)+V((0,0,.5*g*seconds**2*u*(1-u)))


def apex(a,b,seconds,g):
    u=max(0,min(1,.5+(b.z-a.z)/(g*seconds**2)))
    return u,flight(a,b,seconds,g,u)


def gravity(scene,cfg):
    scale=scene.unit_settings.scale_length
    g=-scene.gravity.z if cfg.scene_gravity else cfg.gravity/scale
    if cfg.scene_gravity and (not scene.use_gravity or scene.gravity.xy.length>1e-6):
        raise ValueError('Enable downward Z-only gravity or set manual gravity')
    if g<=0:
        raise ValueError('Gravity must point down')
    return g


def signature(scene,rig,cfg):
    ad=rig.animation_data
    return (rig.session_uid,ad.action.session_uid if ad and ad.action else None,
            cfg.start,cfg.end,cfg.floor,cfg.width,cfg.tolerance,cfg.scene_gravity,cfg.gravity,
            scene.render.fps,scene.render.fps_base,scene.unit_settings.scale_length,
            scene.use_gravity,tuple(scene.gravity),*(getattr(cfg,k) for k in PARTS))


def cached(scene,rig,cfg):
    data=_cache.get(scene.session_uid)
    if data and data['signature']==signature(scene,rig,cfg):
        return data


def scan(ctx,rig,cfg,jump):
    scene=ctx.scene
    a,b=cfg.start,cfg.end
    if not 2<=b-a<=600:
        raise ValueError('Choose a range of 3–601 frames')
    g=gravity(scene,cfg) if jump else None
    f0,sub=scene.frame_current,scene.frame_subframe
    points=[]
    try:
        for f in range(a,b+1):
            scene.frame_set(f)
            points.append(analyze(rig.evaluated_get(ctx.evaluated_depsgraph_get()),cfg))
    finally:
        scene.frame_set(f0,subframe=sub)
    runs=[]
    for state,indices in groupby(range(len(points)),lambda i:points[i].state):
        ids=list(indices)
        runs.append((a+ids[0],a+ids[-1],state))
    data=dict(signature=signature(scene,rig,cfg),points=points,runs=runs,
              source=[s.center for s in points],arc=None)
    if jump:
        duration=(b-a)*scene.render.fps_base/scene.render.fps
        p,q=points[0].center,points[-1].center
        arc=[flight(p,q,duration,g,i/(b-a)) for i in range(b-a+1)]
        u,top=apex(p,q,duration,g)
        data.update(arc=arc,seconds=duration,top=top,peak=a+u*(b-a),
                    change=max((s.center-v).length for s,v in zip(points,arc)))
    return data


def apply_jump(ctx,rig,cfg,data):
    scene=ctx.scene
    a,b=cfg.start,cfg.end
    root=rig.pose.bones['root']
    anim,path,curves=validate(rig,root,a,b)
    if root.parent or root.bone.use_connect:
        raise ValueError('A free top-level root is required')
    if data['change']<1e-6:
        raise ValueError('The sampled center already follows this arc')
    f0,sub=scene.frame_current,scene.frame_subframe
    original,slot=anim.action,anim.action_slot
    locations={}
    helpers={}
    # On Zero Point these four non-deforming bones inherit translation
    # through both a parent and a full Child Of. Cancel the parent term.
    for part in ('hand','foot'):
        for suffix in ('_l','_r'):
            name='ik_'+part+suffix
            bone=rig.pose.bones.get(name)
            if not bone or not bone.constraints:
                continue
            con=bone.constraints[0]
            if (len(bone.constraints)!=1 or con.type!='CHILD_OF' or con.target!=rig
                    or con.subtarget!=part+suffix or con.influence!=1 or con.mute
                    or not bone.parent or bone.bone.use_deform):
                raise ValueError('Unexpected export constraint on '+name)
            _,channel,sources=validate(rig,bone,a,b,export_helper=True)
            helpers[name]=(channel,sources,{},bone.location.copy())
    expected={}
    copy=None
    try:
        for f in range(a-1,b+2):
            scene.frame_set(f)
            ev=rig.evaluated_get(ctx.evaluated_depsgraph_get())
            bone=ev.pose.bones['root']
            value=bone.location.copy()
            delta=V()
            if a<f<b:
                delta=data['arc'][f-a]-data['source'][f-a]
                transform=ev.matrix_world.to_3x3() @ bone.bone.matrix_local.to_3x3()
                value+=transform.inverted() @ delta
            for name,(_,_,samples,_) in helpers.items():
                helper=ev.pose.bones[name]
                parent=helper.parent
                basis=(ev.matrix_world @ parent.matrix @ parent.bone.matrix_local.inverted()
                       @ helper.bone.matrix_local).to_3x3()
                samples[f]=helper.location-basis.inverted() @ delta
            expected[f]={p.name:ev.matrix_world @ p.head+delta for p in ev.pose.bones}
            locations[f]=value
        copy=original.copy()
        copy.name=original.name+' | Flight'
        copy.use_fake_user=False
        anim.action=copy
        anim.action_slot=next(s for s in copy.slots if s.identifier==slot.identifier)
        bake(rig,path,curves,locations)
        for channel,sources,samples,_ in helpers.values():
            bake(rig,channel,sources,samples)
        for f in range(a-1,b+2):
            scene.frame_set(f)
            ev=rig.evaluated_get(ctx.evaluated_depsgraph_get())
            for name,goal in expected[f].items():
                distance=(ev.matrix_world @ ev.pose.bones[name].head-goal).length
                if not isfinite(distance) or distance>.0005:
                    raise ValueError(f'{name} shifted at {f}. Original action restored')
            if not a<=f<=b:
                continue
            error=(mass(ev,cfg)[0]-data['arc'][f-a]).length
            if not isfinite(error) or error>1e-4:
                raise ValueError(f'Arc missed at {f}. Original action restored')
        original.use_fake_user=True
        return copy.name
    except Exception:
        if copy is not None:
            anim.action=original
            anim.action_slot=slot
            for name,(_,_,_,old) in helpers.items():
                rig.pose.bones[name].location=old
            bpy.data.actions.remove(copy)
        raise
    finally:
        scene.frame_set(f0,subframe=sub)


class MT_Physics(bpy.types.PropertyGroup):
    show: BoolProperty(name='Mass and support',default=False)
    segments: BoolProperty(name='Segment points')
    advanced: BoolProperty(name='Floor and weights')
    width: FloatProperty(name='Foot width (rig units)',default=.10,min=.005,precision=3)
    floor: FloatProperty(name='Floor Z',subtype='DISTANCE')
    tolerance: FloatProperty(name='Contact band',default=.025,min=.0001,subtype='DISTANCE')
    start: IntProperty(name='Start',default=8,min=-1048573,max=1048573)
    end: IntProperty(name='End',default=26,min=-1048573,max=1048573)
    scene_gravity: BoolProperty(name='Scene gravity',default=True)
    gravity: FloatProperty(name='Gravity (m/s²)',default=9.81,min=.01,max=1000)
    page: IntProperty(default=0,min=0,options={'SKIP_SAVE'})


for key,value in PARTS.items():
    MT_Physics.__annotations__[key]=FloatProperty(name=key.capitalize(),default=value,min=.01,max=100)


class MOTION_OT_physics(bpy.types.Operator):
    bl_idname='motion_tools.physics'
    bl_label='Auto Physics'
    bl_options={'UNDO'}
    mode: EnumProperty(items=[(s,s.title(),'') for s in ('SCAN','ARC','APPLY','CLEAR','RANGE','START','END','BACK','MORE')])

    @classmethod
    def poll(cls,ctx):
        return supported(rig_for(ctx))

    def execute(self,ctx):
        scene=ctx.scene
        cfg=scene.mt_physics
        rig=rig_for(ctx)
        mode=self.mode
        uid=scene.session_uid
        try:
            if mode=='CLEAR':
                _cache.pop(uid,None)
            elif mode=='RANGE':
                cfg.start,cfg.end=((scene.frame_preview_start,scene.frame_preview_end)
                    if scene.use_preview_range else (scene.frame_start,scene.frame_end))
            elif mode in ('START','END'):
                setattr(cfg,mode.lower(),scene.frame_current)
            elif mode in ('BACK','MORE'):
                cfg.page+=1 if mode=='MORE' else -1
            else:
                old=cached(scene,rig,cfg)
                if mode=='APPLY' and (not old or old['arc'] is None):
                    raise ValueError('Preview the jump arc first')
                data=scan(ctx,rig,cfg,mode!='SCAN')
                if mode=='APPLY':
                    if any((x-y).length>1e-5 for x,y in zip(old['source'],data['source'])):
                        _cache.pop(uid,None)
                        raise ValueError('Animation changed. Preview again')
                    result=apply_jump(ctx,rig,cfg,data)
                    _cache.pop(uid,None)
                    self.report({'INFO'},'Verified '+result)
                else:
                    _cache[uid]=data
                cfg.page=0
                cfg.show=True
        except (ValueError,RuntimeError) as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}
        redraw(ctx)
        return {'FINISHED'}


class MOTION_PT_physics(bpy.types.Panel):
    bl_label='Auto Physics'
    bl_idname='MOTION_PT_physics'
    bl_space_type='VIEW_3D'
    bl_region_type='UI'
    bl_category='Motion Tools'
    bl_order=-4

    @classmethod
    def poll(cls,ctx):
        return supported(rig_for(ctx))

    def draw(self,ctx):
        layout=self.layout
        scene=ctx.scene
        cfg=scene.mt_physics
        rig=rig_for(ctx)
        def button(row,mode,text):
            row.operator('motion_tools.physics',text=text).mode=mode
        layout.prop(cfg,'show')
        if cfg.show:
            try:
                sample,_=live_sample(ctx,rig)
            except ValueError:
                layout.label(text='Check terrain coverage and ray range')
                return
            box=layout.box()
            box.label(text=sample.state+'   '+sample.feet)
            if sample.margin is not None:
                box.label(text=f'Static margin   {sample.margin:+.3f} BU')
            box.label(text=f'Mass center Z   {sample.center.z:.3f} BU')
            box.prop(cfg,'segments')
        layout.prop(cfg,'advanced',icon='TRIA_DOWN' if cfg.advanced else 'TRIA_RIGHT',emboss=False)
        if cfg.advanced:
            box=layout.box()
            for key in ('floor','tolerance','width'):
                box.prop(cfg,key)
            box.label(text='Relative weights · per side')
            for key in PARTS:
                box.prop(cfg,key)
        row=layout.row(align=True)
        row.prop(cfg,'start')
        row.prop(cfg,'end')
        row=layout.row(align=True)
        for mode,label in [('START','Set start'),('END','Set end'),('RANGE','Timeline')]:
            button(row,mode,label)
        layout.prop(cfg,'scene_gravity')
        if not cfg.scene_gravity:
            layout.prop(cfg,'gravity')
        row=layout.row(align=True)
        button(row,'SCAN','Scan Support')
        button(row,'ARC','Preview Jump')
        data=cached(scene,rig,cfg)
        if not data:
            return
        if data['arc']:
            box=layout.box()
            box.label(text=f"Flight   {data['seconds']:.3f} s")
            box.label(text=f"Apex   {data['top'].z:.3f} BU at {data['peak']:.2f}")
            box.label(text=f"Max shift   {data['change']:.3f} BU")
            box.label(text='Cyan source   /   Gold target')
            box.label(text='Airborne interval only')
            button(box,'APPLY','Apply Flight on Copy')
        runs=data['runs']
        layout.label(text='Source contact intervals')
        for start,end,state in runs[cfg.page*5:cfg.page*5+5]:
            layout.operator('motion_tools.support_frame',text=f'{start}–{end}    {state}').frame=start
        if len(runs)>5:
            row=layout.row()
            if cfg.page:
                button(row,'BACK','Previous')
            if (cfg.page+1)*5<len(runs):
                button(row,'MORE','Next')
        button(layout,'CLEAR','Clear Preview')


def live_sample(ctx,rig):
    scene=ctx.scene
    deps=ctx.evaluated_depsgraph_get()
    advanced=getattr(rig,'mt_advanced',None)
    ground=None
    if advanced and advanced.trial and (rig.mt_gait.terrain if rig.mt_gait.landings else advanced.terrain) and scene.mt_terrain.mesh:
        from .terrain import Ground
        ground=Ground(scene.mt_terrain.mesh.evaluated_get(deps),scene.mt_terrain.distance)
    return analyze(rig.evaluated_get(deps),scene.mt_physics,ground),ground


def draw():
    ctx=bpy.context
    scene=ctx.scene
    cfg=scene.mt_physics
    if not cfg.show or not ctx.space_data.overlay.show_overlays:
        return
    rig=rig_for(ctx)
    if not supported(rig):
        return
    import gpu
    from gpu_extras.batch import batch_for_shader
    try:
        sample,ground=live_sample(ctx,rig)
    except ValueError:
        return
    data=cached(scene,rig,cfg)
    line=gpu.shader.from_builtin('POLYLINE_UNIFORM_COLOR')
    dots=gpu.shader.from_builtin('POINT_UNIFORM_COLOR')

    def paint(pts,color,size,points=False):
        shader=dots if points else line
        batch=batch_for_shader(shader,'POINTS' if points else 'LINE_STRIP',{'pos':pts})
        shader.bind()
        shader.uniform_float('color',color)
        if points:
            shader.uniform_float('size',size)
        else:
            shader.uniform_float('viewportSize',gpu.state.viewport_get()[2:])
            shader.uniform_float('lineWidth',size)
        batch.draw(shader)

    depth,blend=gpu.state.depth_test_get(),gpu.state.blend_get()
    try:
        gpu.state.depth_test_set('NONE')
        gpu.state.blend_set('ALPHA')
        advanced=getattr(rig,'mt_advanced',None)
        if (advanced and advanced.trial and rig.animation_data and
                rig.animation_data.action in (advanced.trial,advanced.source) and advanced.paths):
            path=advanced.paths
            paint([p.before for p in path],CYAN,3)
            paint([p.after for p in path],GOLD,3)
            ends=[p.after for p in path if p.boundary]
            if ends:
                paint(ends,GOLD,10,True)
        elif data:
            paint(data['source'],CYAN,3)
            paint(data['source'],CYAN,5,True)
            if data['arc']:
                paint(data['arc'],GOLD,3)
                paint([data['arc'][0],data['top'],data['arc'][-1]],GOLD,10,True)
        color={'Inside support':GREEN,'Outside support':RED,'Below floor':RED,
               'Narrow contact':GOLD}.get(sample.state,WHITE)
        floor=[V((p.x,p.y,cfg.floor)) for p in sample.polygon]
        if ground:
            try:
                for p in floor:
                    p.z=ground.hit(p)[0]
            except ValueError:
                return
        if len(floor)>1:
            paint(floor+floor[:1],color,3)
        if floor:
            paint(floor,color,6,True)
        projected=sample.center.copy()
        projected.z=sum(p.z for p in floor)/len(floor) if floor else cfg.floor
        if cfg.segments:
            paint(sample.parts,(1.,.75,.95,1.),7,True)
        paint([sample.center,projected],color,2)
        paint([projected],color,10,True)
        paint([sample.center],(.02,.035,.07,1.),19,True)
        paint([sample.center],color,14,True)
    finally:
        gpu.state.depth_test_set(depth)
        gpu.state.blend_set(blend)


class MOTION_OT_support_frame(bpy.types.Operator):
    bl_idname='motion_tools.support_frame'
    bl_label='Go to interval'
    frame: IntProperty()
    def execute(self,ctx):
        ctx.scene.frame_set(self.frame)
        return {'FINISHED'}


@persistent
def reset(*_):
    _cache.clear()


classes=(MT_Physics,MOTION_OT_physics,MOTION_OT_support_frame,MOTION_PT_physics)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.Scene.mt_physics=bpy.props.PointerProperty(type=MT_Physics)
    for group in (bpy.app.handlers.load_pre,bpy.app.handlers.undo_post,bpy.app.handlers.redo_post):
        group.append(reset)
    if not bpy.app.background:
        _handles.append(bpy.types.SpaceView3D.draw_handler_add(draw,(),'WINDOW','POST_VIEW'))


def unregister():
    while _handles:
        bpy.types.SpaceView3D.draw_handler_remove(_handles.pop(),'WINDOW')
    for group in (bpy.app.handlers.load_pre,bpy.app.handlers.undo_post,bpy.app.handlers.redo_post):
        group.remove(reset)
    reset()
    del bpy.types.Scene.mt_physics
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
