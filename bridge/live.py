"""Run inside Cascadeur. Keep the temporary rig and trial rows local to the session."""
from pathlib import Path
import runpy
from time import perf_counter
import numpy as np
import csc

ROOT = Path(__file__).resolve().parents[1]
sample = runpy.run_path(str(ROOT/'bridge/sample.py'))
trainer = runpy.run_path(str(ROOT/'tests/train_body.py'))


def begin(app, rig):
    sm = app.get_scene_manager()
    original = sm.current_scene()
    scratch = sm.create_application_scene()
    sm.set_current_scene(scratch)
    try:
        csc.app.ProjectLoader.load_from(str(Path(rig).resolve(strict=True)),scratch.domain_scene())
    except Exception:
        sm.set_current_scene(original)
        sm.remove_application_scene(scratch)
        raise
    return dict(original=original,scratch=scratch,batches=[])


def batch(app, state, count, seed):
    scratch = state['scratch']
    if app.get_scene_manager().current_scene() != scratch:
        raise RuntimeError('Training tab changed')
    t = perf_counter()
    rows, stats = sample['trials'](app, scratch, count, seed)
    state['batches'].append(rows)
    stats.update(seconds=round(perf_counter()-t,3),seed=seed)
    return stats


def finish(app,state):
    sm = app.get_scene_manager()
    if sm.current_scene() == state['scratch'] and state['original'] in sm.scenes():
        sm.set_current_scene(state['original'])
        sm.remove_application_scene(state['scratch'])
    state.clear()


def metrics(rows, w):
    x,d = trainer['inputs'](rows[:,:34])
    y = rows[:,34:]
    pred = (np.tanh(x@w['w']+w['b'])@w['v']+w['c'])*d
    def mean(x):
        return float(np.linalg.norm(x,axis=1).mean())
    return dict(cog=mean(pred[:,:3]-y[:,:3]), torso=mean(pred[:,3:6]-y[:,3:6]),
                shoulder=mean(pred[:,6:9]-y[:,6:9]), swivel=float(abs(pred[:,9:]-y[:,9:]).mean()))


def fit(state, test_batches, seed):
    t = perf_counter()
    train = np.concatenate(state['batches'][:-test_batches])
    test = np.concatenate(state['batches'][-test_batches:])
    if len(train)<32 or len(test)<8:
        raise ValueError('Insufficient AutoPosing examples')
    signatures = {row[:34].round(5).tobytes() for row in train}
    if any(row[:34].round(5).tobytes() in signatures for row in test):
        raise ValueError('Overlapping live inputs')
    with np.load(ROOT/'training-data/body-pairs.npz',allow_pickle=False) as data:
        cmu = np.concatenate([data[k] for k in data.files if k.startswith('train_')])
    augmented = np.concatenate((train,trainer['mirror'](train)))
    weights = trainer['train'](cmu,live=augmented,seed=seed)
    seconds = perf_counter()-t
    with np.load(ROOT/'motion_tools/body.npz',allow_pickle=False) as shipped:
        baseline = metrics(test,shipped)
    # No rig, poses or original model data leave the application. Only the fitted
    # parameters and aggregate measurements are returned. Anchors come from CMU.
    return dict(weights={k:v.tolist() for k,v in weights.items()},training_seconds=round(seconds,3),
                live_train=len(train),live_test=len(test),cmu_train=len(cmu),seed=seed,
                live_metrics=dict(shipped=baseline,candidate=metrics(test,weights)))
