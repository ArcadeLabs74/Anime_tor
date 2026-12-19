"""Contact-driven adjustments for forward Zero Point locomotion."""
from math import radians, sin, cos, pi
from mathutils import Vector as V, Quaternion as Q
from .advanced import runs

UP=V((0,0,1))
X=V((1,0,0))
ROT='rotation_quaternion'


def curls():
    for side,sign in [('l',1),('r',-1)]:
        for j,digit in enumerate(('index','middle','ring','pinky')):
            for i,angle in enumerate((16,25,13),1):
                yield f'{digit}_0{i}_{side}',sign*(angle+2*j)


def channels():
    return ([(name,ROT) for name in ('CTRL_COG','spine_01','neck_01')]
            +[(name,ROT) for name,_ in curls()]
            +[('CTRL_arm_pole_'+side,'location') for side in 'lr'])


def signal(flags,strides,fps,jump):
    """Filter support and foot separation. Mark takeoff and landing independently."""
    n=len(strides)
    radius=max(1,round(.09*fps))
    def smooth(values,i):
        return sum((radius+1-abs(j))*values[min(n-1,max(0,i+j))]
                   for j in range(-radius,radius+1))/(radius+1)**2
    support=[int(l)-int(r) for l,r in zip(*flags.values())]
    compression=[0.]*n
    drive=[(-14,48,.12)]*n
    if jump:
        for a,b in runs([not l and not r for l,r in zip(*flags.values())]):
            if b-a+1<.25*fps:
                continue
            # Shoulder angle, elbow flexion and elbow spread. Blend around
            # observed flight events, including the backswing before push-off.
            keys=[(a-.42*fps,-14,48,.12),(a-.21*fps,-86,31,.18),
                  (a+.015*fps,24,72,.22),((a+b)/2,-5,43,.13),
                  (b+1,-38,63,.36),(b+1+.17*fps,-23,47,.16),
                  (b+1+.34*fps,-33,34,.15),(b+1+.53*fps,-14,48,.12)]
            for (lo,*u),(hi,*v) in zip(keys,keys[1:]):
                for i in range(max(0,int(lo)),min(n,int(hi)+1)):
                    if i<lo:
                        continue
                    t=(i-lo)/(hi-lo)
                    t=t*t*(3-2*t)
                    drive[i]=tuple(x+(y-x)*t for x,y in zip(u,v))
            for start,stop in [(a-round(.38*fps),a),(b+1,b+1+round(.37*fps))]:
                for i in range(max(start,0),min(stop,n)):
                    compression[i]=sin(pi*(i-start)/max(1,stop-start))**2
    return [(smooth(support,i),max(-1.,min(1.,smooth(strides,i))),compression[i],
             smooth(strides,i+round(.065*fps)),drive[i])
            for i in range(n)]


def torso(pb,values,f,phase,jump,running,gain):
    load,stride,compress=phase[:3]
    if jump:
        load=stride=0.
    def turn(name,rotation):
        b=pb[name]
        rest=b.bone.matrix_local.to_quaternion()
        values[name,ROT][f]=rest.inverted()@rotation@rest@b.rotation_quaternion
    yaw=radians((4 if running else 3)*stride*gain)
    tilt=radians(2.4*load*gain)
    lean=radians((9*compress+(5 if running else 0))*gain)
    turn('CTRL_COG',Q(UP,yaw)@Q((0,1,0),-tilt))
    turn('spine_01',Q(UP,-2*yaw)@Q((0,1,0),1.35*tilt)@Q(X,lean))
    turn('neck_01',Q(UP,.75*yaw)@Q(X,-.65*lean))


def fingers(pb,values,f,running,gain):
    for name,angle in curls():
        b=pb[name]
        rest=b.bone.matrix_local.to_quaternion()
        q=rest.inverted()@Q((0,1,0),radians(angle*(1.65 if running else 1)))@rest
        values[name,ROT][f]=b.rotation_quaternion.slerp(q,gain)


def arm(ev,side,phase,jump,running,gain,original):
    """Construct elbow and wrist together around the evaluated shoulder."""
    pb=ev.pose.bones
    world=ev.matrix_world
    upper,lower=pb['upperarm_'+side],pb['lowerarm_'+side]
    shoulder=world@upper.head
    a,b=[(world.to_3x3()@joint.vector).length for joint in (upper,lower)]
    root=pb['root']
    basis=(world@root.matrix@root.bone.matrix_local.inverted()).to_quaternion()
    sign=1 if side=='l' else -1
    out=basis@X*sign
    front=basis@V((0,-1,0))
    up=basis@UP
    lead=max(-1.,min(1.,(phase[3] if running else phase[1])*sign))
    delta=original-shoulder
    if jump:
        swing,bend,spread=phase[4]
        cross=-.02
    elif running:
        swing=-35+26*lead
        bend=97+14*lead
        spread=.24
        cross=-.34-.27*lead
    else:
        swing=-8+11*lead
        bend=26+20*lead+11*lead**2
        spread=.12
        cross=-.035-.045*lead
    def direction(angle,offset):
        return (front*sin(radians(angle))-up*cos(radians(angle))+out*offset).normalized()
    u=direction(swing,spread)
    v=direction(swing+bend,cross)
    wrist=u*a+v*b
    guide=u*a+(u-v).normalized()*.52
    target=shoulder+delta.lerp(wrist,gain)
    pole=world@pb['CTRL_arm_pole_'+side].head
    return target,pole.lerp(shoulder+guide,gain)
