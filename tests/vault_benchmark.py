"""Compare pinned hand edits to held-out multi-limb motion. Run on Zero-Point-Terrain."""
import bpy,sys
from pathlib import Path
from statistics import mean
from tempfile import TemporaryDirectory
from zipfile import ZipFile
root=Path(__file__).resolve().parents[1]
with TemporaryDirectory() as tmp:
    with ZipFile(root/'motion_tools-0.21.0.zip') as archive:
        archive.extractall(Path(tmp)/'motion_tools')
    sys.path.insert(0,tmp)
    import motion_tools as addon
    from motion_tools.posing import Solve,COG,LIMBS
    addon.register()
    ctx=bpy.context
    s=ctx.scene
    rig=ctx.object
    pb=rig.pose.bones
    rig.animation_data.action=bpy.data.actions['Vault']
    frames=[]
    for f in range(1,22):
        s.frame_set(f)
        frames.append([pb[n].head.copy() if n==COG else pb[n].tail.copy()
                       for n in ('lowerarm_l','lowerarm_r',COG)])
    s.mt_pose.expanded='--expanded' in sys.argv
    s.mt_pose.coordinated='--body' in sys.argv
    statuses={}
    results=[]
    wins=0
    for i,row in enumerate(frames):
        s.frame_set(i+1)
        for side,key in enumerate(('CTRL_arm_ik_l','CTRL_arm_ik_r')):
            assert bpy.ops.motion_tools.select_control(target=key)=={'FINISHED'}
            for j,future in enumerate(frames):
                delta=future[side]-row[side]
                if not (1<=abs(i-j)<=8 and .005<delta.length<.32 and (future[2]-row[2]).length<=.24):
                    continue
                errors=[]
                for strength in (0.,.5,1.):
                    s.mt_pose.learned=True
                    s.mt_pose.strength=strength
                    solver=Solve.configured(ctx)
                    try:
                        solver.preview(ctx,delta,.35,.65)
                        statuses[solver.proposal_status]=statuses.get(solver.proposal_status,0)+1
                        errors.append((pb[COG].head-future[2]).length)
                    except ValueError:
                        errors.append(None)
                    finally:
                        solver.restore(ctx)
                results.append(errors)
    complete=[r for r in results if None not in r]
    print('Modes',statuses)
    print('Vault total',len(results),'comparable',len(complete),'failures',[col.count(None) for col in zip(*results)])
    print('Mean COG error BU',*[round(mean(col),6) for col in zip(*complete)])
    print('Full mix closer',sum(r[2]<r[0]-1e-6 for r in complete))
    assert len(results)==234 and len(complete)>100
    print('PASS Vault benchmark')
    addon.unregister()
