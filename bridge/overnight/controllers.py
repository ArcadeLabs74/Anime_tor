"""Runs inside Cascadeur on a scratch rig. No scene or animation files are saved."""
from pathlib import Path
import runpy
import numpy as np
import csc

HERE = Path(__file__).resolve().parent
schema = runpy.run_path(str(HERE/'dataset.py'))
base = runpy.run_path(str(HERE.parent/'live.py'))
names = schema['JOINTS']
axes = base['sample']['AXES']
begin,finish = base['begin'],base['finish']


def batch(app,state,groups,seed,varied=False,targeted=False):
    view = state['scratch']
    if app.get_scene_manager().current_scene()!=view:
        raise RuntimeError('Keep the temporary training tab active')
    scene = view.domain_scene()
    editor = app.get_tools_manager().get_tool('AutoPosingTool').editor(view)
    bv,mv = scene.behaviour_viewer(),scene.model_viewer()
    owners = [bv.get_behaviour_owner(k) for k in bv.get_behaviours('AutoPosingLink')]
    if not owners:
        raise RuntimeError('No AutoPosing links')
    def init(model,update,domain,session):
        session.take_selector().select({owners[0]},owners[0])
        editor.add(session)
        session.take_selector().select(set(),csc.model.ObjectId.null())
    if not any(editor.entity_id(k) is not None for k in owners):
        if not scene.modify_with_session('Enable temporary AutoPosing',init):
            raise RuntimeError('Cannot activate AutoPosing')
    linked = {mv.get_object_name(k).replace('_MainPoint',''):editor.entity_id(k) for k in owners
              if '_MainPoint' in mv.get_object_name(k)}
    ids = [linked[name] for name in names]
    if any(v is None for v in ids):
        raise RuntimeError('Missing AutoPosing links')
    E = csc.domain.EntityDataType
    def read():
        return np.array([list(csc.domain.get_entity_data(scene,k,E.Position,0)) for k in ids])@axes.T
    ref = read()
    length = schema['scale'](ref)
    rng = np.random.default_rng(seed)
    trials,labels = [],[]
    for group in groups:
        # Keep the previous distribution on half of the new trials.
        wide = varied and rng.random() < .5
        pool = list(schema['GROUPS'].values())[group]
        active = list(rng.choice(pool,2 if group==6 else 1,replace=False))
        if targeted and group==6 and rng.random()<.65:
            hand = int(rng.choice([7,10]))
            active = [hand,int(rng.choice([j for j in pool if j!=hand]))]
        # Feet start planted. Free the wrist or ankle downstream of a moved elbow or knee.
        fixed = {13,16}
        if group in (0,1,6):
            fixed.update((7,10))
        for joint in active:
            if joint in (6,9,12,15):
                fixed.discard(joint+1)
        fixed.difference_update(active)
        targets = ref.copy()
        for hand,sign in [(7,1),(10,-1)]:
            targets[hand] += length*np.array([sign*rng.uniform(-.55 if wide else -.45,-.05),
                                              rng.uniform(-.6 if wide else -.45,.04),
                                              rng.uniform(-.08,.68 if wide else .42)])
        for foot in (13,16):
            targets[foot] += length*np.r_[rng.uniform(-.09,.09),rng.uniform(-.23,.23),0.]*(1.5 if wide else 1.)
        solver = csc.domain.Strategy(scene,'Temporary controller trial')
        def update(*args):
            session = solver.find_session()
            for j in sorted(locked):
                csc.domain.store_entity_data(session,ids[j],E.Locked,True,args[-1])
                csc.domain.store_entity_data(session,ids[j],E.Position,
                                             (axes.T@targets[j]).tolist(),args[-1])
        solver.activate()
        try:
            locked = fixed|set(active)
            # Keep the same constraints during both solves.
            solver.update(update,[0],ids[active[0]])
            start = read()
            targets = start.copy()
            for joint in active:
                direction = rng.normal(size=3)
                if joint in (13,16):
                    direction[2] = abs(direction[2])
                low = .17 if targeted and wide and group in (0,6) else .04
                targets[joint] += length*direction/np.linalg.norm(direction)*rng.uniform(low,.4 if wide else .28)
            solver.update(update,[0],ids[active[0]])
            end = read()
        finally:
            solver.rollback()
        if np.max(np.abs(read()-ref))>.0005*length:
            raise RuntimeError('Rollback mismatch')
        moves = np.linalg.norm(end-start,axis=1)/length
        if not np.isfinite(moves).all() or moves.max()>.95 or moves[active].min()<.01:
            continue
        if fixed and moves[list(fixed)].max()>.01:
            continue
        # Projected controller locations describe the feasible target for this example.
        mask = np.array([i in locked for i in range(len(ids))])
        row = schema['encode'](start[None],end[None],mask[None])[0]
        trials.append(row)
        labels.append(group)
    return dict(rows=np.asarray(trials,dtype='f').tolist(),group=labels)
