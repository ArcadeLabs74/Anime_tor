"""Transient AutoPosing trials. Runs on Cascadeur's GUI thread via its local script service."""
from collections import Counter
import numpy as np

# Coordinates in Motion Tools are X left, Y back, Z up.
AXES = np.array([[1., 0., 0.], [0., 0., -1.], [0., 1., 0.]])
CHAINS = [(a+'_'+side, b+'_'+side, c+'_'+side)
          for a,b,c in [('upperarm','lowerarm','hand'), ('thigh','calf','foot')]
          for side in 'lr']
PINS = [c for a,b,c in CHAINS]
NAMES = [k for chain in CHAINS for k in chain] + ['pelvis','spine_02']
norm = np.linalg.norm


def unit(v):
    length = norm(v)
    if length < 1e-6:
        raise ValueError("degenerate")
    return v / length


def rotation(a, b):
    a, b = unit(a), unit(b)
    axis = np.cross(a,b)
    angle = np.arctan2(norm(axis), a @ b)
    if angle > .45:
        raise ValueError("large turn")
    return axis * (angle / max(norm(axis), 1e-9))


def rotate(v, rotation_vector):
    t = norm(rotation_vector)
    if t < 1e-8:
        return v
    u = rotation_vector / t
    return v*np.cos(t) + np.cross(u,v)*np.sin(t) + u*(u@v)*(1-np.cos(t))


def swivel(start, end, chain):
    def plane(p):
        a,b,c = [p[k] for k in chain]
        axis = unit(c-a)
        arm = unit(b-a)
        return axis, arm-axis*(axis@arm)
    u,r = plane(start)
    v,t = plane(end)
    if min(norm(r),norm(t)) < .12 or u@v < .5:
        return 0.
    # Shortest-arc transport of r about the change in limb direction.
    k = np.cross(u,v)
    r = r + np.cross(k,r) + np.cross(k,np.cross(k,r))/(1+u@v)
    return np.clip(np.arctan2(v@np.cross(r,t),r@t),-.35,.35)


def example(start, end, side, requested):
    lengths = [norm(start[b]-start[a])+norm(start[c]-start[b]) for a,b,c in CHAINS]
    arm = lengths[side]
    delta = (end[PINS[side]]-start[PINS[side]]) / arm
    shift = (end['pelvis']-start['pelvis']) / arm
    drift = max(norm(end[k]-start[k])/arm for k in PINS if k != PINS[side])
    if drift > .005 or norm(delta-requested) > .005:
        raise ValueError("missed pin or target")
    if norm(shift) > .38 or norm(delta) < .01:
        raise ValueError("range")
    def torso(p):
        left, right = p['upperarm_l'],p['upperarm_r']
        return (left+right)*.5-p['pelvis'], left-right
    a,b = torso(start)
    c,d = torso(end)
    lean = rotation(a,c)
    shoulders = rotation(rotate(b,lean),d)
    coords = [(start[k]-start['spine_02'])/arm for k in [a for a,b,c in CHAINS]+PINS]
    row = np.r_[side,.35,.65,delta,np.ravel(coords),np.array(lengths)/arm,
                shift,lean,shoulders,[swivel(start,end,chain) for chain in CHAINS]]
    if row.shape != (47,) or not np.isfinite(row).all():
        raise RuntimeError("Invalid reach data")
    return row, drift


def trials(app, view, count, seed):
    import csc
    sc = view.domain_scene()
    bv, mv = sc.behaviour_viewer(), sc.model_viewer()
    tool = app.get_tools_manager().get_tool('AutoPosingTool').editor(view)
    ids = [bv.get_behaviour_owner(b) for b in bv.get_behaviours('AutoPosingLink')]
    if not ids:
        raise RuntimeError("Rig has no AutoPosing links")
    def init(model,update,domain,session):
        session.take_selector().select({ids[0]},ids[0])
        tool.add(session)
        session.take_selector().select(set(),csc.model.ObjectId.null())
    if not any(tool.entity_id(i) is not None for i in ids):
        if not sc.modify_with_session('Set up AutoPosing',init):
            raise RuntimeError("AutoPosing setup failed")
    links = {mv.get_object_name(i).replace('_MainPoint',''):tool.entity_id(i)
             for i in ids if '_MainPoint' in mv.get_object_name(i)}
    if any(links.get(k) is None for k in NAMES):
        raise RuntimeError("Expected a UE5 mannequin with AutoPosing controllers")
    E = csc.domain.EntityDataType
    def snapshot():
        return {k:AXES @ np.array(list(csc.domain.get_entity_data(
            sc,links[k],E.Position,0)),dtype=float) for k in NAMES}
    base = snapshot()
    rng = np.random.default_rng(seed)
    rows, rejected, peak = [], Counter(), 0.
    for index in range(count):
        side = index % 2
        key = PINS[side]
        a,b,c = CHAINS[side]
        arm = norm(base[a]-base[b])+norm(base[b]-base[c])
        # Choose unrelated starts on each trial. Pin both feet and both wrists.
        targets = {k:base[k].copy() for k in PINS}
        for hand,sign in [('hand_l',1),('hand_r',-1)]:
            targets[hand] += arm*np.array([sign*rng.uniform(-.52,-.08),
                                          rng.uniform(-.50,.08),rng.uniform(-.12,.48)])
        delta = unit(rng.normal(size=3))*rng.uniform(.035,.38)
        strategy = csc.domain.Strategy(sc,'Temporary reach')
        def move(*args):
            session = strategy.find_session()
            for name in PINS:
                csc.domain.store_entity_data(session,links[name],E.Locked,True,args[-1])
                csc.domain.store_entity_data(session,links[name],E.Position,
                                             (AXES.T @ targets[name]).tolist(),args[-1])
        strategy.activate()
        try:
            strategy.update(move,[0],links[key])
            start = snapshot()
            targets[key] = start[key]+arm*delta
            strategy.update(move,[0],links[key])
            end = snapshot()
            try:
                row, drift = example(start,end,side,delta)
                rows.append(row)
                peak = max(peak,drift)
            except ValueError as exc:
                rejected[str(exc)] += 1
        finally:
            strategy.rollback()
        if norm(snapshot()[key]-base[key]) > .0001*arm:
            raise RuntimeError('Rollback failed')
    return np.asarray(rows,dtype='f').reshape(-1,47), dict(
        attempted=count, accepted=len(rows), rejected=dict(rejected), max_pin_drift=float(peak))
