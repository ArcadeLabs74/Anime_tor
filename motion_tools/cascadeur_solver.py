"""Fixed script for Cascadeur's /run endpoint. See bridge/autopose/BRIDGE.md."""
from pathlib import Path
import csc
import numpy as np

AXIS = np.array([[1.,0.,0.],[0.,0.,-1.],[0.,1.,0.]])
CHAINS = {tip+'_'+s: (upper+'_'+s,lower+'_'+s)
          for tip,upper,lower in [('hand','upperarm','lowerarm'),('foot','thigh','calf')]
          for s in 'lr'}


def solve(app, view, limbs, moves):
    scene = view.domain_scene()
    bv, mv = scene.behaviour_viewer(), scene.model_viewer()
    editor = app.get_tools_manager().get_tool('AutoPosingTool').editor(view)
    owners = [bv.get_behaviour_owner(b) for b in bv.get_behaviours('AutoPosingLink')]
    if not owners:
        raise RuntimeError('Manny has no AutoPosing links')

    def init(model, update, domain, session):
        session.take_selector().select({owners[0]}, owners[0])
        editor.add(session)
        session.take_selector().select(set(), csc.model.ObjectId.null())

    if not any(editor.entity_id(i) is not None for i in owners):
        if not scene.modify_with_session('Enable scratch AutoPosing', init):
            raise RuntimeError('Cannot activate AutoPosing')
    ids = {mv.get_object_name(i).replace('_MainPoint',''):editor.entity_id(i)
           for i in owners if '_MainPoint' in mv.get_object_name(i)}
    E = csc.domain.EntityDataType
    controls = [*CHAINS,'pelvis','head']
    names = controls+['neck_01']+[k for chain in CHAINS.values() for k in chain]

    def read():
        return {k:AXIS @ np.array(list(csc.domain.get_entity_data(scene,ids[k],E.Position,0)))
                for k in names}

    base = read()
    def size(key):
        a,b = CHAINS[key]
        return np.linalg.norm(base[a]-base[b])+np.linalg.norm(base[b]-base[key])

    length = size('hand_l')
    goals = {k:base[a]+size(k)*np.array(limbs[k]) for k,(a,b) in CHAINS.items()}
    tx = csc.domain.Strategy(scene,'Blender AutoPosing preview')

    def edit(*args):
        session = tx.find_session()
        for k in controls:
            csc.domain.store_entity_data(session,ids[k],E.Locked,k in goals,args[-1])
            if k in goals:
                point = (AXIS.T @ goals[k]).tolist()
                csc.domain.store_entity_data(session,ids[k],E.Position,point,args[-1])

    tx.activate()
    try:
        tx.update(edit,[0],ids['hand_l'])
        initial = read()
        goals = {k:initial[k]+length*np.array(v) for k,v in moves.items()}
        active = max(moves,key=lambda k:np.linalg.norm(moves[k]))
        tx.update(edit,[0],ids[active])
        final = read()
    finally:
        tx.rollback()
    if max(np.linalg.norm(readback-base[k]) for k,readback in read().items())>.0005*length:
        raise RuntimeError('Scratch rollback failed')
    return dict(length=float(length),initial={k:v.tolist() for k,v in initial.items()},
                final={k:v.tolist() for k,v in final.items()})


def preview(app, args):
    manager=app.get_scene_manager()
    original=manager.current_scene()
    scratch=manager.create_application_scene()
    try:
        manager.set_current_scene(scratch)
        csc.app.ProjectLoader.load_from(str(Path(args['sample']).resolve(strict=True)),scratch.domain_scene())
        return solve(app,scratch,args['limbs'],args['moves'])
    finally:
        manager.set_current_scene(original)
        manager.remove_application_scene(scratch)


result = preview(app,ARGS)
