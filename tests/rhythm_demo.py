from pathlib import Path
import sys,bpy
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
import motion_tools as addon
addon.register()
ctx=bpy.context
ctx.preferences.filepaths.save_version=0
for source,kind in [('Locomotion','Walk'),('Run','Run'),('Jump','Jump')]:
    bpy.ops.wm.open_mainfile(filepath=str(root/f'Zero-Point-{source}.blend'))
    s=ctx.scene
    r=ctx.object
    s.mt_physics.start,s.mt_physics.end=1,s.frame_end
    s.mt_physics.show=False
    r.mt_natural.terrain=kind=='Walk'
    r.mt_natural.coordinated=True
    print(kind,r.animation_data.action.name,flush=True)
    print(addon.natural.polish(ctx,r),flush=True)
    r.animation_data.action.name=kind+' | Coordinated'
    bpy.ops.wm.save_as_mainfile(filepath=str(root/f'Zero-Point-Rhythm-{kind}.blend'))
addon.unregister()
