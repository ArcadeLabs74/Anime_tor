"""Sampled bend guards for upright forward-facing Zero Point actions.

These are conservative animation constraints, not human range-of-motion data.
Pass the returned state to the next integer sample of the same continuous take.
"""
from math import degrees, isfinite

# Segment-vector angles in degrees. A straight knee or elbow measures zero.
MAX_BEND = {'knee': 145., 'elbow': 155.}
MAX_SWIVEL = 90.
MIN_STABLE_BEND = 3.
ANKLE_RANGE = (12., 135.)
MAX_WRIST = 75.


def _unit(vector, label):
    if not all(isfinite(x) for x in vector) or vector.length < 1e-7:
        raise ValueError('Degenerate joint direction on ' + label)
    return vector.normalized()


def _bend(kind, side, upper, lower, previous):
    label = f'{kind} {side}'
    a = _unit(upper, label)
    b = _unit(lower, label)
    angle = degrees(a.angle(b))
    if angle > MAX_BEND[kind]:
        raise ValueError(f'Excessive {label} bend ({angle:.1f}°)')
    axis = _unit(upper + lower, label)
    prior = None
    if previous is not None:
        old_axis, old_direction = previous
        if old_axis.dot(axis) < 0:
            raise ValueError('Abrupt limb reversal on ' + label)
        # Transport the previous bend plane with the limb. A normal arm swing
        # changes the limb axis even when the elbow has not twisted at all.
        prior = old_axis.rotation_difference(axis) @ old_direction
    if angle < MIN_STABLE_BEND:
        # IK pole direction becomes ill-conditioned near full extension.
        # Preserve the last reliable direction across the straight interval.
        return (axis, prior) if prior is not None else None
    direction = _unit(upper - axis * upper.dot(axis), label)
    if prior is not None and degrees(prior.angle(direction)) > MAX_SWIVEL:
        raise ValueError('Bend plane flipped on ' + label)
    # Zero Point faces local -Y. Elbows can swing outward during a reach.
    if kind == 'knee' and direction.y >= 0:
        raise ValueError('Backward ' + label)
    if kind == 'elbow' and direction.y < -.5:
        raise ValueError('Forward inversion on ' + label)
    return axis, direction


def check(ev, previous=None, *, wrists=False, follow_heading=False):
    """Reject invalid sampled limb bends and return detached bend-plane state.

    Enable wrist checks on rebuilt hands. The legacy jump actions explicitly
    key sideways hand targets. Keep their authored rotations unless replaced.
    """
    pb = ev.pose.bones
    root = pb['root']
    local = (root.matrix @ root.bone.matrix_local.inverted()).to_quaternion().inverted()
    if follow_heading:
        # A turning actor can face away from the stationary animation root.
        from mathutils import Quaternion
        from math import atan2
        side=local @ (pb['thigh_l'].head-pb['thigh_r'].head)
        if side.xy.length<.01:
            raise ValueError('Undefined pelvis heading')
        local=Quaternion((0,0,1),-atan2(side.y,side.x)) @ local
    state = {}
    for side in 'lr':
        for kind, upper, lower in (('knee', 'thigh_', 'calf_'), ('elbow', 'upperarm_', 'lowerarm_')):
            key = kind + '_' + side
            a = local @ pb[upper + side].vector
            b = local @ pb[lower + side].vector
            state[key] = _bend(kind, side, a, b, previous.get(key) if previous else None)
            if kind == 'knee':
                foot = _unit(local @ pb['foot_' + side].vector, 'foot ' + side)
                angle = degrees(b.angle(foot))
                if not ANKLE_RANGE[0] <= angle <= ANKLE_RANGE[1]:
                    raise ValueError(f'Ankle {side} outside bend range ({angle:.1f}°)')
            elif wrists:
                hand = _unit(local @ pb['hand_' + side].vector, 'hand ' + side)
                angle = degrees(b.angle(hand))
                if angle > MAX_WRIST:
                    raise ValueError(f'Excessive wrist {side} bend ({angle:.1f}°)')
    return state
