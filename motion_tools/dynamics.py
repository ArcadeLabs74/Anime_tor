"""Zero Point support prediction, constrained body translation and collision review."""
from dataclasses import dataclass
from math import sqrt, isfinite, degrees
from itertools import combinations
import bpy
from mathutils import Vector as V, Matrix
from bpy.app.handlers import persistent
from bpy.props import BoolProperty, FloatProperty, IntProperty, EnumProperty, PointerProperty
from . import physics as ph
from .ghost import rig_for
from .posing import LIMBS, COG
from .lock import validate,bake
from .trajectory import redraw

_cache={}
_handles=[]


def clamp(t):
    return min(1.,max(0.,t))


def nearest(a,b,p):
    d=b-a
    return a+d*clamp((p-a).dot(d)/max(d.length_squared,1e-16))


def closest(a,b,c,d):
    """Segment minimum is the line minimum or an endpoint projection."""
    u,v,w=b-a,d-c,a-c
    aa,ab,bb,aw,bw=u.dot(u),u.dot(v),v.dot(v),u.dot(w),v.dot(w)
    det=aa*bb-ab*ab
    if det>1e-10*aa*bb:
        s,t=(ab*bw-bb*aw)/det,(aa*bw-ab*aw)/det
        if 0<=s<=1 and 0<=t<=1:
            return a+u*s,c+v*t
    return min([(a,nearest(c,d,a)),(b,nearest(c,d,b)),
                (nearest(a,b,c),c),(nearest(a,b,d),d)],key=lambda pair:(pair[0]-pair[1]).length_squared)


def box_pair(a,b,lo,hi):
    # Along a segment squared distance to a box is piecewise quadratic.
    delta=b-a
    split={0.,1.}
    for i in range(3):
        if abs(delta[i])>1e-10:
            for edge in (lo,hi):
                split.add(clamp((edge[i]-a[i])/delta[i]))
    ts=sorted(split)
    for left,right in zip(ts,ts[1:]):
        mid=a+delta*((left+right)/2)
        num=den=0.
        for i in range(3):
            if mid[i]<lo[i] or mid[i]>hi[i]:
                bound=lo[i] if mid[i]<lo[i] else hi[i]
                num+=(bound-a[i])*delta[i]
                den+=delta[i]**2
        if den:
            split.add(max(left,min(right,num/den)))
    def pair(t):
        p=a+delta*t
        q=V(tuple(max(lo[i],min(hi[i],p[i])) for i in range(3)))
        return p,q
    return min(map(pair,split),key=lambda pq:(pq[0]-pq[1]).length_squared)


def capsules(rig,scale):
    pb=rig.pose.bones
    world=rig.matrix_world
    scale*=max(abs(v) for v in world.to_scale())
    for name,radius in [('head',.095),('trunk',.126)]+[
            (name+'_'+side,r) for side in 'lr' for name,r in
            [('upperarm',.052),('lowerarm',.043),('hand',.04),('thigh',.071),('calf',.05),('foot',.035)]]:
        if name=='trunk':
            a,b=pb['pelvis'].head,pb['spine_03'].tail
        else:
            bone=pb[name]
            a,b=bone.head,bone.tail
            if name.startswith('foot'):
                b=pb['ball_'+name[-1]].tail
            if name=='head':
                a,b=a.lerp(b,.26),a.lerp(b,.68)
        yield name,world@a,world@b,radius*scale


def adjacent(x,y):
    a,_,side=x.partition('_')
    b,_,other=y.partition('_')
    if a=='head' and b=='trunk':
        return True
    if a=='trunk' and b in ('upperarm','thigh'):
        return True
    return side==other and (a,b) in {('upperarm','lowerarm'),('lowerarm','hand'),
                                     ('thigh','calf'),('calf','foot')}


def obstacles(settings):
    boxes={}
    if settings.obstacle:
        boxes['box']=settings.obstacle
    if settings.collection:
        for obj in settings.collection.all_objects:
            if obj.type=='MESH' and obj!=settings.obstacle:
                boxes['box '+obj.name]=obj
    return boxes


def detect(rig,settings,floor,boxes=None):
    shapes=list(capsules(rig,settings.radius))
    hits={}
    def record(label,p,q,depth):
        if depth>settings.slop:
            hits[label]=(depth,p.lerp(q,.5))
    if settings.self_hits:
        for (x,a,b,r),(y,c,d,s) in combinations(shapes,2):
            if not adjacent(x,y):
                p,q=closest(a,b,c,d)
                record(x+' / '+y,p,q,r+s-(p-q).length)
    for name,a,b,r in shapes:
        if settings.ground_hits:
            p=min((a,b),key=lambda v:v.z)
            q=p.copy()
            q.z=floor
            record(name+' / floor',p,q,floor+r-p.z)
        for label,box in (boxes or {}).items():
            p,q=box_pair(a,b,*box)
            record(name+' / '+label,p,q,r-(p-q).length)
    return hits


def bounds(obj,deps):
    if not obj:
        return None
    ob=obj.evaluated_get(deps)
    coords=[ob.matrix_world@V(p) for p in ob.bound_box]
    return tuple(V(tuple(fn(v[i] for v in coords) for i in range(3))) for fn in (min,max))


@dataclass
class Frame:
    pose: object
    tips: dict
    hits: dict
    location: V
    local: Matrix
    limits: list
    basis: Matrix
    prediction: V=None
    margin: float=None
    sites: tuple=()
    surface: float=0.
    knees_ok: bool=True


def measure(ctx,rig,correct=False,*,contacts=False,terrain=None):
    scene=ctx.scene
    cfg,settings=scene.mt_physics,scene.mt_dynamics
    a,b=cfg.start,cfg.end
    if not 2<=b-a<=600:
        raise ValueError('Use 3–601 frames')
    boxes=obstacles(settings)
    if any(obj.find_armature()==rig for obj in boxes.values()):
        raise ValueError('Choose a separate obstacle mesh')
    g=ph.gravity(scene,cfg)
    data=[]
    for f in range(a,b+1):
        scene.frame_set(f)
        deps=ctx.evaluated_depsgraph_get()
        ev=rig.evaluated_get(deps)
        pb=ev.pose.bones
        world=ev.matrix_world
        cog=pb[COG]
        basis=cog.parent.matrix@cog.parent.bone.matrix_local.inverted()@cog.bone.matrix_local
        local=(world@basis).to_3x3().inverted()
        tips={}
        limits=[]
        for key,(u,l) in LIMBS.items():
            upper,lower=pb[u],pb[l]
            if correct and not any(con.type=='IK' and con.subtarget==key and not con.mute
                                   and con.influence>.999 for con in lower.constraints):
                raise ValueError(f'Full IK required at frame {f}')
            tips[key]=world@lower.tail
            center=pb[key].head-upper.head
            reach=(upper.length+lower.length)*.997
            limits.append((center,reach))
        ground=None
        surface=cfg.floor
        if terrain:
            from .terrain import Ground
            ground=Ground(terrain.mesh.evaluated_get(deps),terrain.distance)
            heights=[ground.hit(p)[0] for _,p in ph.soles(ev,cfg)]
            surface=sum(heights)/len(heights)
        data.append(Frame(ph.analyze(ev,cfg,ground),tips,detect(ev,settings,surface,{k:bounds(o,deps) for k,o in boxes.items()}),
                          cog.location.copy(),local,limits,basis.to_3x3()))
        data[-1].surface=surface
        if terrain:
            data[-1].knees_ok=all(terrain.min_bend-.2<=degrees(pb[u].vector.angle(pb[l].vector))<=terrain.max_bend+.2
                                  for key,(u,l) in LIMBS.items() if key.startswith('CTRL_leg'))
        if contacts:
            data[-1].sites=tuple(p for _,p in ph.soles(ev,cfg))
    fps=scene.render.fps/scene.render.fps_base
    for i,row in enumerate(data):
        if row.pose.state not in ('Inside support','Outside support'):
            continue
        l,r=max(0,i-1),min(len(data)-1,i+1)
        velocity=(data[r].pose.center-data[l].pose.center)*(fps/(r-l))
        tau=sqrt(max(0,row.pose.center.z-row.surface)/g)
        row.prediction=row.pose.center.xy+velocity.xy*tau
        row.margin=ph.margin(row.pose.polygon,row.prediction)
    return data


def score(rows):
    return sum(min(0,row.margin or 0)**2 for row in rows)**.5


def plan(rows,scene):
    """Invert the first-order velocity term, then taper at stance boundaries."""
    cfg=scene.mt_physics
    options=scene.mt_dynamics
    fps=scene.render.fps/scene.render.fps_base
    g=ph.gravity(scene,cfg)
    shifts=[V((0,0)) for _ in rows]
    for i in range(1,len(rows)-1):
        row=rows[i]
        if row.margin is None:
            continue
        goal=V((0,0))
        # Aim at an inset hull so temporal smoothing can round the edges.
        center=sum(row.pose.polygon,V((0,0)))/len(row.pose.polygon)
        poly=[p.lerp(center,options.inset) for p in row.pose.polygon]
        if ph.margin(poly,row.prediction)<0:
            p=row.prediction
            closest_point=min((nearest(a,b,p) for a,b in zip(poly,poly[1:]+poly[:1])),
                              key=lambda q:(p-q).length_squared)
            goal=closest_point-p
        k=fps*sqrt(max(0,row.pose.center.z-row.surface)/g)
        shifts[i]=(goal+shifts[i-1]*k)/(1+k)
    for _ in range(2):
        shifts=[(shifts[i-1]+v*2+shifts[i+1])/4
                if 0<i<len(rows)-1 and rows[i].margin is not None else V((0,0))
                for i,v in enumerate(shifts)]
    for i,(row,v) in enumerate(zip(rows,shifts)):
        fade=min(1.,i/5,(len(rows)-1-i)/5)
        for j in range(max(0,i-4),min(len(rows),i+5)):
            if rows[j].margin is None:
                fade=min(fade,abs(j-i)/5)
        v*=options.strength*fade/0.8
        if v.length>options.limit:
            v.length=options.limit
        # Limit translation along this ray to reachable limb spheres.
        delta=row.local@V((v.x,v.y,0))
        # Convert local displacement to pose axes using the same frame basis.
        delta=row.basis@delta
        if delta.length>1e-8:
            for center,radius in row.limits:
                if center.length>radius and (center-delta).length>radius:
                    delta*=0
                    break
                if (center-delta).length>radius:
                    low,high=0.,1.
                    for _ in range(14):
                        mid=(low+high)*.5
                        if (center-delta*mid).length<=radius:
                            low=mid
                        else:
                            high=mid
                    delta*=low
        shifts[i]=row.basis.inverted()@delta
    return shifts


def matches(rows,preview):
    if not preview or len(rows)!=len(preview):
        return False
    return all((a.pose.center-b.pose.center).length<1e-5 and (a.location-b.location).length<1e-5
               and a.hits.keys()==b.hits.keys()
               and all((p-b.tips[k]).length<1e-5 for k,p in a.tips.items())
               for a,b in zip(rows,preview))


def safe(before,after,moved=None,offsets=None):
    for i,(src,dst) in enumerate(zip(before,after)):
        if any((p+(offsets[i] if key==moved else V())-dst.tips[key]).length>.0005
               for key,p in src.tips.items()):
            return False
        if (src.margin is None)!=(dst.margin is None):
            return False
        if any(depth>src.hits.get(pair,(0,None))[0]+.001 for pair,(depth,_) in dst.hits.items()):
            return False
    return True


def solve(ctx,rig,before,keep,preview=None):
    cfg=ctx.scene.mt_physics
    if score(before)<1e-5:
        raise ValueError('No supported frames need balance correction')
    anim,path,curves=validate(rig,rig.pose.bones[COG],cfg.start,cfg.end)
    if len(curves)!=3:
        raise ValueError('Key all three COG location channels first')
    original,slot=anim.action,anim.action_slot
    shifts=plan(before,ctx.scene)
    for gain in (1.,.5,.25,.125):
        trial=original.copy()
        accepted=False
        try:
            trial.use_fake_user=False
            trial.name=original.name+' | Balance'
            anim.action=trial
            anim.action_slot=next(s for s in trial.slots if s.identifier==slot.identifier)
            locations={cfg.start+i:row.location+gain*shifts[i] for i,row in enumerate(before)}
            bake(rig,path,curves,locations)
            after=measure(ctx,rig,True)
            if isfinite(score(after)) and score(after)<score(before)-1e-6 and outside(after)<=outside(before) and safe(before,after):
                if keep:
                    if not matches(after,preview):
                        raise ValueError('Result changed. Preview again')
                    original.use_fake_user=True
                    accepted=True
                return after
        finally:
            if not accepted:
                anim.action=original
                anim.action_slot=slot
                bpy.data.actions.remove(trial)
    raise ValueError('No safe improvement. Try a shorter stance or check reach and overlaps')


def signature(scene,rig):
    opt=scene.mt_dynamics
    return (ph.signature(scene,rig,scene.mt_physics),opt.strength,opt.inset,opt.limit,opt.radius,opt.slop,
            opt.self_hits,opt.ground_hits,opt.task,opt.gap,opt.hand_limit,opt.fade,tuple((k,o.session_uid) for k,o in obstacles(opt).items()))


def active(scene,rig):
    data=_cache.get(scene.session_uid)
    if data and data[0]==signature(scene,rig):
        return data[1:]


class MT_Dynamics(bpy.types.PropertyGroup):
    task: EnumProperty(name='Correction',items=[
        ('BODY','Balance body','Shift the body while retaining hand and foot positions'),
        ('l','Clear left hand','Move the left wrist away from the box'),
        ('r','Clear right hand','Move the right wrist away from the box')])
    gap: FloatProperty(name='Extra gap',default=.01,min=0,max=.1,subtype='DISTANCE')
    fade: IntProperty(name='Blend frames',default=6,min=1,max=30)
    hand_limit: FloatProperty(name='Max hand shift',default=.20,min=.001,max=.6,subtype='DISTANCE')
    strength: FloatProperty(name='Compensation',subtype='FACTOR',default=.96,min=0,max=1)
    inset: FloatProperty(name='Support inset',subtype='FACTOR',default=.30,min=0,max=.6)
    limit: FloatProperty(name='Max shift',subtype='DISTANCE',min=.001,max=.4,default=.14)
    radius: FloatProperty(name='Capsule scale',default=1,min=.25,max=2)
    slop: FloatProperty(name='Ignore overlap',subtype='DISTANCE',default=.008,min=0)
    self_hits: BoolProperty(name='Self contact',default=True)
    ground_hits: BoolProperty(name='Floor',default=True)
    collection: PointerProperty(name="More boxes",type=bpy.types.Collection)
    obstacle: PointerProperty(name='Box obstacle',type=bpy.types.Object,poll=lambda self,o:o.type=='MESH')
    show: BoolProperty(name='Draw results',default=True)
    page: IntProperty(min=0,default=0,options={'SKIP_SAVE'})


class MOTION_OT_dynamics(bpy.types.Operator):
    bl_idname='motion_tools.dynamics'
    bl_label='Dynamic balance'
    bl_options={'UNDO'}
    mode: EnumProperty(items=[(x,x.title(),'') for x in ('SCAN','PREVIEW','APPLY','CLEAR','NEXT','PREV')])

    @classmethod
    def poll(cls,ctx):
        return ph.supported(rig_for(ctx))

    def execute(self,ctx):
        s=ctx.scene
        opts=s.mt_dynamics
        rig=rig_for(ctx)
        frame,sub=s.frame_current,s.frame_subframe
        uid=s.session_uid
        try:
            if self.mode=='CLEAR':
                _cache.pop(uid,None)
            elif self.mode in ('NEXT','PREV'):
                opts.page+=1 if self.mode=='NEXT' else -1
            else:
                old=active(s,rig)
                apply=self.mode=='APPLY'
                if apply and (not old or old[1] is None):
                    raise ValueError('Preview the correction first')
                before=measure(ctx,rig,self.mode!='SCAN')
                if apply and not matches(before,old[0]):
                    _cache.pop(uid,None)
                    raise ValueError('Pose or contacts changed. Preview again')
                after=None
                if self.mode!='SCAN':
                    if opts.task=='BODY':
                        after=solve(ctx,rig,before,apply,old[1] if apply else None)
                    else:
                        from .clearance import clear
                        after=clear(ctx,rig,before,opts.task,apply,old[1] if apply else None)
                if apply:
                    self.report({'INFO'},'Applied to '+rig.animation_data.action.name)
                    before,after=after,None
                _cache[uid]=(signature(s,rig),before,after)
                opts.page=0
                opts.show=True
                s.mt_physics.show=True
        except (ValueError,RuntimeError) as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}
        finally:
            if self.mode in ('SCAN','PREVIEW','APPLY'):
                s.frame_set(frame,subframe=sub)
        redraw(ctx)
        return {'FINISHED'}


def outside(rows):
    return sum(r.margin is not None and r.margin<0 for r in rows)


def alerts(rows,start):
    # Merge consecutive frames for each pair and link the deepest overlap.
    result=[]
    for pair in sorted({k for row in rows for k in row.hits}):
        segment=[]
        for i in range(len(rows)+1):
            if i<len(rows) and pair in rows[i].hits:
                segment.append((rows[i].hits[pair][0],start+i))
            elif segment:
                depth,peak=max(segment)
                result.append((segment[0][1],segment[-1][1],pair,peak,depth))
                segment=[]
    return sorted(result)


class MOTION_PT_dynamics(bpy.types.Panel):
    bl_label='Balance and Collisions'
    bl_idname='MOTION_PT_dynamics'
    bl_space_type='VIEW_3D'
    bl_region_type='UI'
    bl_category='Motion Tools'
    bl_order=-5

    @classmethod
    def poll(cls,ctx):
        return ph.supported(rig_for(ctx))

    def draw(self,ctx):
        s=ctx.scene
        cfg,opt=s.mt_physics,s.mt_dynamics
        ui=self.layout
        def button(row,mode,label):
            row.operator('motion_tools.dynamics',text=label).mode=mode
        row=ui.row(align=True)
        row.prop(cfg,'start')
        row.prop(cfg,'end')
        row.operator('motion_tools.physics',text='Timeline').mode='RANGE'
        row=ui.row()
        row.prop(opt,'self_hits')
        row.prop(opt,'ground_hits')
        ui.prop(opt,'obstacle')
        ui.prop(opt,'collection')
        row=ui.row(align=True)
        row.prop(opt,'radius',text='Radius')
        row.prop(opt,'slop',text='Ignore')
        button(ui,'SCAN','Scan Balance and Contacts')
        ui.prop(opt,'task')
        if opt.task=='BODY':
            ui.prop(opt,'strength')
            ui.prop(opt,'inset')
            ui.prop(opt,'limit')
            button(ui,'PREVIEW','Preview Body Shift')
        else:
            ui.prop(opt,'gap')
            ui.prop(opt,'fade')
            ui.prop(opt,'hand_limit')
            button(ui,'PREVIEW','Preview Hand Clearance')
        data=active(s,rig_for(ctx))
        if not data:
            return
        rows,after=data
        box=ui.box()
        box.label(text=f'Outside support   {outside(rows)} of {sum(r.margin is not None for r in rows)}')
        i=s.frame_current-cfg.start
        if 0<=i<len(rows):
            m=rows[i].margin
            box.label(text=f'Dynamic margin   {m:+.3f} BU' if m is not None else 'No support area')
        valid=[(r.margin,j) for j,r in enumerate(rows) if r.margin is not None]
        if valid:
            m,j=min(valid)
            box.operator('motion_tools.support_frame',text=f'Lowest   {m:+.3f} BU at {cfg.start+j}').frame=cfg.start+j
        if after:
            box.label(text=f'Preview   {outside(after)} outside')
            box.label(text=f'Excess score   {score(rows):.3f} → {score(after):.3f}')
            if opt.task!='BODY':
                box.label(text=f'Preview overlaps   {len(alerts(after,cfg.start))}')
            button(box,'APPLY','Apply on Action Copy')
        events=alerts(rows,cfg.start)
        ui.label(text=f'Overlap intervals   {len(events)}')
        for a,b,pair,f,d in events[opt.page*3:opt.page*3+3]:
            box=ui.box()
            box.label(text=f'{a}–{b}   {pair}')
            box.operator('motion_tools.support_frame',text=f'Peak {d:.3f} BU at {f}').frame=f
        if len(events)>3:
            row=ui.row()
            if opt.page:
                button(row,'PREV','Back')
            if (opt.page+1)*3<len(events):
                button(row,'NEXT','More')
        row=ui.row()
        row.prop(opt,'show')
        button(row,'CLEAR','Clear')


def draw():
    ctx=bpy.context
    s=ctx.scene
    if not s.mt_dynamics.show or not ctx.space_data.overlay.show_overlays:
        return
    rig=rig_for(ctx)
    if not ph.supported(rig):
        return
    result=active(s,rig)
    if not result:
        return
    rows,after=result
    i=s.frame_current-s.mt_physics.start
    if not 0<=i<len(rows):
        return
    import gpu
    from gpu_extras.batch import batch_for_shader
    line=gpu.shader.from_builtin('POLYLINE_UNIFORM_COLOR')
    dot=gpu.shader.from_builtin('POINT_UNIFORM_COLOR')
    def mark(points,color,size,points_only=False):
        shader=dot if points_only else line
        batch=batch_for_shader(shader,'POINTS' if points_only else 'LINE_STRIP',{'pos':points})
        shader.bind()
        shader.uniform_float('color',color)
        if points_only:
            shader.uniform_float('size',size)
        else:
            shader.uniform_float('viewportSize',gpu.state.viewport_get()[2:])
            shader.uniform_float('lineWidth',size)
        batch.draw(shader)
    depth=gpu.state.depth_test_get()
    try:
        gpu.state.depth_test_set('NONE')
        floor=s.mt_physics.floor
        for series,color in [(rows,ph.CYAN),(after,ph.GOLD)]:
            if not series:
                continue
            row=series[i]
            if after:
                if s.mt_dynamics.task=='BODY':
                    mark([r.pose.center for r in series],color,2)
                else:
                    mark([r.tips['CTRL_arm_ik_'+s.mt_dynamics.task] for r in series],color,3)
            if row.margin is not None:
                q=V((*row.prediction,floor))
                mark([V((*row.pose.center.xy,floor)),q],color,3)
                mark([q],color,12,True)
        if rows[i].hits:
            mark([p for _,p in rows[i].hits.values()],ph.RED,16,True)
    finally:
        gpu.state.depth_test_set(depth)


@persistent
def reset(*_):
    _cache.clear()


classes=(MT_Dynamics,MOTION_OT_dynamics,MOTION_PT_dynamics)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.Scene.mt_dynamics=PointerProperty(type=MT_Dynamics)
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
    del bpy.types.Scene.mt_dynamics
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
