"""Run through the Cascadeur script server. All edits use a disposable Manny tab."""
from pathlib import Path
import numpy as np
import csc

AXES = np.array([[1.,0.,0.],[0.,0.,-1.],[0.,1.,0.]])
CASES = [
    ('two_hands', {'hand_l':[.05,-.36,.34], 'hand_r':[-.05,-.36,.34]}, ['foot_l','foot_r']),
    ('asymmetric', {'hand_l':[.19,-.27,.36], 'hand_r':[.05,-.13,.14]}, ['foot_l','foot_r','pelvis']),
    ('step_reach', {'hand_r':[.04,-.28,.27], 'foot_l':[.0,-.2,.17]}, ['foot_r','hand_l']),
    ('head_and_hand', {'head':[.05,-.1,-.04], 'hand_l':[.05,-.28,.36]}, ['foot_l','foot_r','hand_r']),
    ('crouch', {'pelvis':[0.,.03,-.17]}, ['foot_l','foot_r'])
]

def run(view):
    sc = view.domain_scene()
    bv, mv = sc.behaviour_viewer(), sc.model_viewer()
    tool = app.get_tools_manager().get_tool('AutoPosingTool').editor(view)
    ids = [bv.get_behaviour_owner(b) for b in bv.get_behaviours('AutoPosingLink')]
    assert ids
    def init(model, update, domain, session):
        session.take_selector().select({ids[0]},ids[0])
        tool.add(session)
        session.take_selector().select(set(),csc.model.ObjectId.null())
    if not any(tool.entity_id(i) is not None for i in ids):
        assert sc.modify_with_session('Set up temporary AutoPosing',init)
    links = {mv.get_object_name(i).replace('_MainPoint',''):tool.entity_id(i)
             for i in ids if '_MainPoint' in mv.get_object_name(i)}
    names = ['hand_l','hand_r','foot_l','foot_r','pelvis','head','upperarm_l','lowerarm_l','upperarm_r']
    E = csc.domain.EntityDataType
    def read():
        return {k:AXES@np.array(list(csc.domain.get_entity_data(sc,links[k],E.Position,0))) for k in names}
    base = read()
    length = sum(np.linalg.norm(base[a]-base[b]) for a,b in [('upperarm_l','lowerarm_l'),('lowerarm_l','hand_l')])
    data = []
    for name, moves, pins in CASES:
        strategy = csc.domain.Strategy(sc,'Measure constrained pose')
        def apply(*args):
            session = strategy.find_session()
            for key, value in goals.items():
                csc.domain.store_entity_data(session,links[key],E.Locked,True,args[-1])
                csc.domain.store_entity_data(session,links[key],E.Position,(AXES.T@value).tolist(),args[-1])
        strategy.activate()
        try:
            goals = {k:base[k].copy() for k in ('hand_l','hand_r','foot_l','foot_r')}
            for side, sign in [('l',1),('r',-1)]:
                goals['hand_'+side] = base['upperarm_'+side]+length*np.array([sign*.05,-.16,-.90])
            strategy.update(apply,[0],links['hand_l'])
            start = read()
            # Release any seeded controller that isn't requested by this case.
            goals = {k:start[k] for k in pins}
            goals.update({k:start[k]+length*np.array(delta) for k,delta in moves.items()})
            def edit(*args):
                for k in ['hand_l','hand_r','foot_l','foot_r','pelvis','head']:
                    if k not in goals:
                        csc.domain.store_entity_data(strategy.find_session(),links[k],E.Locked,False,args[-1])
                apply(*args)
            strategy.update(edit,[0],links[next(iter(moves))])
            end = read()
            data.append(dict(name=name,moves=moves,pins=pins,
                relative_response={k:((end[k]-start[k])/length).tolist() for k in names[:6]},
                target_error=max(float(np.linalg.norm(end[k]-goals[k])/length) for k in moves),
                pin_error=max(float(np.linalg.norm(end[k]-goals[k])/length) for k in pins)))
        finally:
            strategy.rollback()
        assert max(np.linalg.norm(read()[k]-base[k]) for k in names)<.0005*length
    return dict(cases=data,arm_length=float(length))

sm = app.get_scene_manager()
original = sm.current_scene()
scratch = sm.create_application_scene()
sm.set_current_scene(scratch)
try:
    path = Path.home()/'.local/opt/cascadeur/cascadeur-linux/samples/UE5_Manny.casc'
    csc.app.ProjectLoader.load_from(str(path.resolve(strict=True)),scratch.domain_scene())
    result = run(scratch)
finally:
    sm.set_current_scene(original)
    sm.remove_application_scene(scratch)
