"""Switch verified locally loaded CMU actions without importing network data."""
import bpy
from .ghost import rig_for,is_zero


class MT_OT_take(bpy.types.Operator):
    bl_idname='motion_tools.take'
    bl_label='Select Motion Library Take'
    bl_options={'UNDO'}
    action_name: bpy.props.StringProperty()

    def execute(self,ctx):
        rig=rig_for(ctx)
        action=bpy.data.actions.get(self.action_name)
        if not rig or not is_zero(rig) or not action or not action.get('cmu_id'):
            return {'CANCELLED'}
        ad=rig.animation_data
        if (not ad or not ad.action or ad.use_tweak_mode or any(not x.mute for x in ad.nla_tracks)
            or rig.mt_between.trial or rig.mt_advanced.trial or len(action.slots)!=1):
            self.report({'ERROR'},'Finish previews and use a single active action first')
            return {'CANCELLED'}
        ad.action.use_fake_user=True
        ad.action=action
        ad.action_slot=action.slots[0]
        scene=ctx.scene
        scene.frame_start=scene.mt_physics.start=int(action.frame_range[0])
        scene.frame_end=scene.mt_physics.end=int(action.frame_range[1])
        scene.frame_set(scene.frame_start)
        return {'FINISHED'}


class MT_PT_library(bpy.types.Panel):
    bl_label='Motion Library'
    bl_idname='MT_PT_library'
    bl_space_type='VIEW_3D'
    bl_region_type='UI'
    bl_category='Motion Tools'
    bl_order=-24

    @classmethod
    def poll(cls,ctx):
        rig=rig_for(ctx)
        return bool(rig and is_zero(rig) and any(a.get('cmu_id') for a in bpy.data.actions))

    def draw(self,ctx):
        rig=rig_for(ctx)
        ad=rig.animation_data
        ui=self.layout
        ui.label(text='CMU recordings · 30 fps')
        for a in bpy.data.actions:
            if not a.get('cmu_id'):
                continue
            warn=a.get('review_frames',0)
            ui.operator('motion_tools.take',text=a.name[4:],icon='ERROR' if warn else 'ACTION',
                        depress=bool(ad and a==ad.action)).action_name=a.name
        if ad and ad.action and ad.action.get('review_frames'):
            ui.label(text=f"{ad.action['review_frames']} frames need review",icon='ERROR')
