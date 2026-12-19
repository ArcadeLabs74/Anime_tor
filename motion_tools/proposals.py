"""Optional local hand-reach proposals. No Blender or ML runtime dependency."""
from dataclasses import dataclass
from math import isfinite, sqrt
from typing import Protocol

ORDER=('CTRL_arm_ik_l','CTRL_arm_ik_r','CTRL_leg_ik_l','CTRL_leg_ik_r')


@dataclass(frozen=True)
class Reach:
    active: int
    delta: tuple
    joints: tuple
    goals: tuple
    lengths: tuple
    follow: float
    lean: float

    def features(self):
        # Rig axes, spine-relative coordinates normalized by active arm length.
        scale=self.lengths[self.active]
        positions=(self.delta,*self.joints,*self.goals)
        return (float(self.active),self.follow,self.lean,
                *(x/scale for p in positions for x in p),
                *(x/scale for x in self.lengths))


class Provider(Protocol):
    def predict(self,features: tuple) -> tuple:
        """Return three normalized COG displacement components."""
        ...


def suggest(provider,request):
    features=request.features()
    if len(features)!=34 or not all(map(isfinite,features)):
        raise ValueError('Invalid reach input')
    delta=tuple(float(v)*request.lengths[request.active] for v in provider.predict(features))
    if len(delta)!=3 or not all(map(isfinite,delta)) or sqrt(sum(v*v for v in delta))>.24:
        raise ValueError('Invalid pose suggestion')
    return delta
