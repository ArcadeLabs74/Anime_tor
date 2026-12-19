"""Shared normalized reach examples and explicit local approval controls."""
import json
import math
import bpy
from bpy.props import EnumProperty,PointerProperty
from mathutils import Vector as V
from .posing import COG,SPINE,LIMBS,Solve
from .proposals import ORDER,Reach
from . import physics,dynamics,mocap

pending={}
TEXT='Motion Tools Approved.jsonl'


def snapshot(rig):
    pb=rig.pose.bones
    pivot=pb[SPINE].head.copy()
    return (tuple(pb[LIMBS[k][0]].head-pivot for k in ORDER),
            tuple(pb[LIMBS[k][1]].tail.copy() for k in ORDER),
            tuple(sum(pb[n].length for n in LIMBS[k]) for k in ORDER),
            pb[COG].head.copy(),pivot)


def example(start,end,side,pin=.005):
    joints,goals,lengths,body,pivot=start
    delta=end[1][side]-goals[side]
    shift=end[3]-body
    if not .005<delta.length<.32 or shift.length>.24:
        raise ValueError('Hand move must be 0.005–0.32 and body shift at most 0.24 rig units')
    if any((a-b).length>pin for i,(a,b) in enumerate(zip(goals,end[1])) if i!=side):
        raise ValueError('Other endpoints moved beyond the pin tolerance')
    request=Reach(side,delta,joints,[g-pivot for g in goals],lengths,.35,.65)
    row=(*request.features(),*(shift/lengths[side]))
    if len(row)!=37 or not all(math.isfinite(x) and abs(x)<10 for x in row):
        raise ValueError('Invalid features')
    return row


def quality(rig,scene,grounded=False):
    pb=rig.pose.bones
    for k,(a,b) in LIMBS.items():
        if (pb[k].head-pb[b].tail).length>.0005:
            return 'unreachable'
        if math.degrees(pb[a].vector.angle(pb[b].vector))>155:
            return 'bend'
    if grounded:
        points=list(physics.soles(rig,scene.mt_physics))
        if any(abs(min(p.z for key,p in points if key==side)-scene.mt_physics.floor)>.012 for side in 'lr'):
            return 'floor'
    if dynamics.detect(rig,Checks,scene.mt_physics.floor):
        return 'overlap'
    return ''


class Checks:
    radius=.9
    slop=.012
    self_hits=True
    ground_hits=True


def identity(ctx):
    return (ctx.scene.session_uid,ctx.object.session_uid)


class MT_OT_training(bpy.types.Operator):
    bl_idname='motion_tools.training'
    bl_label='Training data'
    bl_options={'UNDO'}
    mode: EnumProperty(items=[(x,x.title(),'') for x in ('START','SAVE','CANCEL','TRANSFER')])

    @classmethod
    def poll(cls,ctx):
        return physics.supported(ctx.object) if ctx.object and ctx.object.type=='ARMATURE' else False

    def execute(self,ctx):
        scene=ctx.scene
        rig=ctx.object
        key=identity(ctx)
        try:
            if self.mode=='TRANSFER':
                src=scene.mt_training_source
                if not src:
                    raise ValueError('Select an animated armature first')
                n=mocap.retarget(ctx,rig,src,src.name)
                self.report({'INFO'},f'Created {n} frames starting at 1. Review the action before training')
            elif self.mode=='CANCEL':
                pending.pop(key,None)
            elif self.mode=='START':
                if not ctx.active_pose_bone or ctx.active_pose_bone.name not in ORDER[:2]:
                    raise ValueError('Select an IK hand in Pose Mode')
                solve=Solve(ctx)
                issue=quality(rig,scene)
                if issue:
                    raise ValueError('Starting pose rejected · '+issue)
                pending[key]=(scene.frame_current_final,ORDER.index(solve.name),snapshot(rig))
                self.report({'INFO'},'Adjust the hand and body on this frame, then approve or discard')
            else:
                if key not in pending:
                    raise ValueError('Capture the start pose first')
                frame,side,start=pending[key]
                if scene.frame_current_final!=frame:
                    raise ValueError('Return to the captured frame')
                issue=quality(rig,scene)
                if issue:
                    raise ValueError('Corrected pose rejected · '+issue)
                row=example(start,snapshot(rig),side)
                text=bpy.data.texts.get(TEXT) or bpy.data.texts.new(TEXT)
                if text.filepath:
                    raise ValueError('Use an internal text block for approved examples')
                text.use_fake_user=True
                text.cursor_set(len(text.lines)-1,character=len(text.lines[-1].body))
                text.write(json.dumps(dict(schema=1,frame=frame,row=row),allow_nan=False)+'\n')
                pending.pop(key,None)
                self.report({'INFO'},'Approved locally. Save the blend to keep this example')
        except (ValueError,RuntimeError,KeyError) as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}
        return {'FINISHED'}


class MT_PT_training(bpy.types.Panel):
    bl_label='Training Data'
    bl_idname='MT_PT_training'
    bl_space_type='VIEW_3D'
    bl_region_type='UI'
    bl_category='Motion Tools'
    bl_options={'DEFAULT_CLOSED'}

    @classmethod
    def poll(cls,ctx):
        return MT_OT_training.poll(ctx)

    def draw(self,ctx):
        ui=self.layout
        ui.prop(ctx.scene,'mt_training_source')
        ui.operator('motion_tools.training',text='Transfer to Action Copy').mode='TRANSFER'
        ui.separator()
        item=pending.get(identity(ctx))
        if item:
            ui.label(text=f'{"Left" if item[1]==0 else "Right"} hand · frame {item[0]:g}')
            ui.operator('motion_tools.training',text='Approve Local Example').mode='SAVE'
            ui.operator('motion_tools.training',text='Discard Capture').mode='CANCEL'
        else:
            ui.operator('motion_tools.training',text='Capture Hand Start').mode='START'
        ui.label(text='Approved examples stay in this blend')


@bpy.app.handlers.persistent
def clear_capture(_):
    pending.clear()


def register():
    for cls in (MT_OT_training,MT_PT_training):
        bpy.utils.register_class(cls)
    bpy.types.Scene.mt_training_source=PointerProperty(type=bpy.types.Object,name='Source rig',
        poll=lambda self,o:o.type=='ARMATURE')
    bpy.app.handlers.load_pre.append(clear_capture)


def unregister():
    pending.clear()
    bpy.app.handlers.load_pre.remove(clear_capture)
    del bpy.types.Scene.mt_training_source
    for cls in (MT_PT_training,MT_OT_training):
        bpy.utils.unregister_class(cls)
