"""Opt-in wrist correction against mesh bounding boxes."""
from mathutils import Vector as V
from . import dynamics as dyn
from .lock import validate,bake


def smooth(value):
    t=dyn.clamp(value)
    return t*t*(3-2*t)


def candidates(ctx,rig,side,rows):
    scene=ctx.scene
    opt=scene.mt_dynamics
    key='CTRL_arm_ik_'+side
    part='hand_'+side
    boxes=dyn.obstacles(opt)
    pairs={name+' / '+label for name in (part,'lowerarm_'+side) for label in boxes}
    overlap=[i for i,row in enumerate(rows) if pairs.intersection(row.hits)]
    if not overlap:
        raise ValueError('No box contact for this hand or forearm')
    if 0 in overlap or len(rows)-1 in overlap:
        raise ValueError('Include a clear frame before and after contact')
    samples=[]
    axes=[V((1,0,0)),V((0,1,0)),V((0,0,1))]
    directions=axes+[-axis for axis in axes]
    required=[[] for _ in directions]
    for i in range(len(rows)):
        scene.frame_set(scene.mt_physics.start+i)
        deps=ctx.evaluated_depsgraph_get()
        ev=rig.evaluated_get(deps)
        bone=ev.pose.bones[key]
        if any(not con.mute and con.influence>1e-6 for con in bone.constraints):
            raise ValueError('Turn off weapon follow for the selected hand')
        if (ev.matrix_world@bone.head-rows[i].tips[key]).length>.0005:
            raise ValueError('Start with a reachable hand target')
        basis=bone.parent.matrix@bone.parent.bone.matrix_local.inverted()@bone.bone.matrix_local
        samples.append((bone.location.copy(),(ev.matrix_world@basis).to_3x3().inverted()))
        if i not in overlap:
            continue
        walls=[dyn.bounds(obj,deps) for label,obj in boxes.items()
               if any(name+' / '+label in rows[i].hits for name in (part,'lowerarm_'+side))]
        _,a,b,r=next(x for x in dyn.capsules(ev,opt.radius) if x[0]==part)
        for axis,distances in zip(directions,required):
            wall=max(axis.dot(p) for box in walls for p in box)
            distance=wall-min(axis.dot(a),axis.dot(b))+r+opt.gap
            distances.append(max(opt.gap,distance))
    # Extend each displacement with smooth approach and release ramps.
    ramp=opt.fade+1
    plans=[]
    for axis,distances in zip(directions,required):
        peak=max(distances)
        if peak>opt.hand_limit:
            continue
        offsets=[0.]*len(rows)
        for j,d in zip(overlap,distances):
            for i in range(max(1,j-ramp+1),min(len(rows)-1,j+ramp)):
                offsets[i]=max(offsets[i],d*smooth(1-abs(i-j)/ramp))
        plans.append((sum(x*x for x in offsets),[axis*x for x in offsets]))
    return key,pairs,samples,sorted(plans,key=lambda row:row[0])


def clear(ctx,rig,before,side,keep,preview):
    cfg=ctx.scene.mt_physics
    if not dyn.obstacles(ctx.scene.mt_dynamics):
        raise ValueError('Choose a box obstacle')
    hand=rig.pose.bones['CTRL_arm_ik_'+side]
    if any(con.type!='CHILD_OF' for con in hand.constraints):
        raise ValueError('Unsupported hand constraint')
    anim,path,curves=validate(rig,hand,cfg.start,cfg.end,inactive_hand=True)
    if len(curves)!=3:
        raise ValueError('Key all three hand location channels first')
    original,slot=anim.action,anim.action_slot
    key,pairs,samples,plans=candidates(ctx,rig,side,before)
    for _,offsets in plans:
        trial=original.copy()
        accepted=False
        try:
            trial.use_fake_user=False
            trial.name=original.name+' | Clear '+side.upper()
            anim.action=trial
            anim.action_slot=next(s for s in trial.slots if s.identifier==slot.identifier)
            locations={cfg.start+i:loc+inv@offsets[i] for i,(loc,inv) in enumerate(samples)}
            bake(rig,path,curves,locations)
            after=dyn.measure(ctx,rig,True)
            if any(pairs.intersection(r.hits) for r in after):
                continue
            if not dyn.safe(before,after,key,offsets):
                continue
            if dyn.outside(after)>dyn.outside(before) or dyn.score(after)>dyn.score(before)+.0001:
                continue
            if keep:
                if not dyn.matches(after,preview):
                    raise ValueError('Clearance changed. Preview again')
                original.use_fake_user=True
                accepted=True
            return after
        finally:
            if not accepted:
                anim.action=original
                anim.action_slot=slot
                import bpy
                bpy.data.actions.remove(trial)
    raise ValueError('No clear path within reach and shift limits. Adjust the pose or range')
