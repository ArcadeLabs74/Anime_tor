"""Small local regression checks. No app connection, no production weights."""
from pathlib import Path
import tempfile
from unittest.mock import patch
import numpy as np
import collect
import network
import dataset
import reach
from dataset import X,Y,N


class FakeLocal:
    def __init__(self, interrupt=False):
        self.interrupt = interrupt
        self.calls = 0

    def run(self, code, groups, seed):
        self.calls += 1
        if self.interrupt and self.calls==3:
            raise ConnectionError('test interruption')
        wanted = groups[1:] if self.calls==1 and len(groups)>1 else groups
        return dict(rows=np.full((len(wanted),X+Y),seed,'f'),group=wanted)


def exercise(folder):
    # Never contact even localhost during this test.
    with patch.object(collect,'offline',lambda:None):
        try:
            collect.assemble(folder,'train',100,FakeLocal(True))
        except ConnectionError:
            pass
        else:
            raise AssertionError('Interruption was not reached')
        saved = folder/'train/000000.npz'
        before = dataset.digest(saved)
        a,g = collect.assemble(folder,'train',100,FakeLocal())
        b,h = collect.assemble(folder,'train',100,None)
        assert np.array_equal(a,b) and np.array_equal(g,h)
        assert dataset.digest(saved)==before
        assert np.array_equal(np.bincount(g),dataset.MIX)
    # Check that loss decreases and interrupted optimizer state reproduces a full run.
    rng = np.random.default_rng(125)
    rows = rng.normal(0,.09,(288,X+Y)).astype('f')
    rows[:,6:X:7] = 0
    rows[:,6] = 1
    rows[:,X:] = rows[:,3:4]*.25
    rows[:,X:X+3] = rows[:,3:6]
    def error(p):
        return abs(network.forward(rows[:,:X],p)[0]-rows[:,X:]).mean()
    direct = network.fit(folder,rows,4)
    assert error(direct)<error(network.initialize())
    resume = folder/'resume'
    resume.mkdir()
    original = network.save
    def stop_after_save(*args,**kwargs):
        original(*args,**kwargs)
        raise InterruptedError
    with patch.object(network,'save',stop_after_save):
        try:
            network.fit(resume,rows,4)
        except InterruptedError:
            pass
    continued = network.fit(resume,rows,4)
    assert all(np.array_equal(direct[k],continued[k]) for k in direct)
    # A pinned hand reach can be mapped into the separate legacy network format.
    points = rng.normal(0,.15,(1,N,3))
    goal = points.copy()
    goal[0,7,1] -= .02
    locks = np.zeros((1,N),bool)
    locks[:,[7,10,13,16]] = True
    hand = reach.hands((dataset.encode(points,goal,locks),np.array([0])))
    assert hand.shape==(1,47) and np.isfinite(hand).all()
    print('PASS · simulated collection resume, group counts, optimizer continuity, hand conversion')


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as temp:
        exercise(Path(temp))
