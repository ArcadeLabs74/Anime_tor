"""Training-only difficult pose replay and independent validation checkpoint selection."""
import json
import numpy as np
from dataset import N,X,Y,write
import network
from limb_ik import project


def yaw(rows,angles):
    # A rigid change of heading rotates start positions, requests and labels together.
    result = rows.copy()
    c,s = np.cos(angles)[:,None],np.sin(angles)[:,None]
    controls = result[:,:X].reshape(-1,N,7)
    for xyz in (controls[:,:,:3],controls[:,:,3:6],result[:,X:].reshape(-1,N,3)):
        x,y = xyz[:,:,0].copy(),xyz[:,:,1].copy()
        xyz[:,:,0] = c*x-s*y
        xyz[:,:,1] = s*x+c*y
    return result


def predict(rows,p):
    return np.concatenate([network.forward(x[:,:X],p)[0] for x in np.array_split(rows,max(1,len(rows)//512))])


def distances(rows,prediction):
    delta = (prediction-rows[:,X:]).reshape(-1,N,3)
    return np.linalg.norm(delta,axis=2)*(rows[:,6:X:7]==0)


class Focus:
    def __init__(self,eligible,validation):
        self.eligible = np.asarray(eligible,dtype=int)
        self.validation = validation
        self.best = None
        self.history = []
        importance = np.ones(N,dtype='f')
        importance[[5,8]] = 1.5  # shoulder positions
        importance[[6,9]] = 2.0  # elbow positions
        importance[[12,15]] = 1.25
        self.weights = np.repeat(importance/importance.mean(),3)

    def augment(self,rows,p,seed):
        rng = np.random.default_rng([seed,83])
        # Rank only hand and multi-target TRAIN examples. No validation or test rows.
        candidates = rows[rng.choice(self.eligible,min(len(self.eligible),50000),replace=False)]
        if not len(candidates):
            return rows
        worst = distances(candidates,predict(candidates,p)).max(axis=1)
        selected = np.flatnonzero(worst>.05)
        if not len(selected):
            return rows
        limit = min(len(selected),max(1,len(candidates)//4))
        indices = selected[np.argsort(worst[selected],kind='stable')[-limit:]]
        angles = np.deg2rad(rng.uniform(3,12,limit)*rng.choice([-1,1],limit))
        return np.concatenate([rows,yaw(candidates[indices],angles)])

    def select(self,p,epoch,replayed):
        examples = self.validation
        raw = predict(examples,p)
        err = distances(examples,raw)
        ik = distances(examples,project(examples[:,:X],raw))
        rate = float((err.max(axis=1)<=.05).mean())
        ik_rate = float((ik.max(axis=1)<=.05).mean())
        mean = float(err.sum()/(examples[:,6:X:7]==0).sum())
        if not np.isfinite(mean):
            raise ArithmeticError('Nonfinite validation error')
        score = (rate,ik_rate,-mean)
        item = dict(epoch=epoch,replay=replayed,whole_pose=rate,whole_pose_ik=ik_rate,
                    mean_free_error=mean)
        self.history.append(item)
        if self.best is None or score>self.best[0]:
            self.best = (score,epoch,{k:v.copy() for k,v in p.items()})
        print(f'Validation · raw {rate:.2%} · IK {ik_rate:.2%} · best epoch {self.best[1]} · replay {replayed:,}')
        return dict(best_epoch=self.best[1],history=json.dumps(self.history),
                    **{'best_'+k:v for k,v in self.best[2].items()})

    def restore(self,f,epoch):
        self.history = json.loads(str(f['history']))
        best = int(f['best_epoch'])
        if len(self.history)!=epoch or not 1<=best<=epoch:
            raise ValueError('Invalid validation history')
        item = self.history[best-1]
        score = (item['whole_pose'],item['whole_pose_ik'],-item['mean_free_error'])
        self.best = (score,best,{k[5:]:f[k].copy() for k in f.files if k.startswith('best_') and k!='best_epoch'})

    def finish(self,folder):
        write(folder/'validation.json',dict(selected_epoch=self.best[1],validation_rows=len(self.validation),
              epochs=self.history))
        print('Exporting best validation epoch',self.best[1])
        return self.best[2]
