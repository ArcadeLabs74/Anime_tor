"""Verify the packaged selector and every take in the saved scene."""
from pathlib import Path
import bpy,tempfile,sys,zipfile,json,hashlib,numpy as np
base=Path(__file__).resolve().parent
report=json.loads((base/'report.json').read_text())
sources=json.loads((base/'sources.json').read_text())
with tempfile.TemporaryDirectory() as temp:
    with zipfile.ZipFile(base.parent/'motion_tools-0.18.0.zip') as z:
        z.extractall(Path(temp)/'motion_tools')
    sys.path.insert(0,temp)
    import motion_tools as addon
    addon.register()
    c=bpy.context
    assert len(report)==len(sources)==12
    for k,row in report.items():
        a=np.load(base/'tracks'/(k+'.npz'),allow_pickle=False)
        assert hashlib.sha256((base/'raw'/('ref'+k+'.bvh')).read_bytes()).hexdigest()==sources[k]['sha256']==str(a['source'])
        assert bpy.ops.motion_tools.take(action_name=row['name'])=={'FINISHED'}
        assert c.object.animation_data.action.get('cmu_id')==k
        assert c.scene.frame_end==row['frames']==len(a['xyz'])
        assert c.scene.frame_current==1
        for f in [1,c.scene.frame_end//2,c.scene.frame_end]:
            c.scene.frame_set(f)
            assert all(np.isfinite(np.array(b.matrix)).all() for b in c.object.pose.bones)
    addon.unregister()
    print('PASS 12 downloaded records, processed tracks, packaged action selector and timeline ranges')
