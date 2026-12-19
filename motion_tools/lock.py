"""World-space contact lock for a freely translatable pose control."""
import math
import bpy


def location_curves(action, slot, path):
    if len(action.layers) != 1 or len(action.layers[0].strips) != 1:
        raise ValueError("Use a single action layer and strip")
    bag = action.layers[0].strips[0].channelbag(slot)
    return {fc.array_index: fc for fc in bag.fcurves if fc.data_path == path}


def validate(rig, bone, start, end, *, export_helper=False, inactive_hand=False):
    if not -1048573 <= start < end <= 1048573 or end - start > 10000:
        raise ValueError("Choose a valid contact interval up to 10,001 frames")
    anim = rig.animation_data
    if not anim or not anim.action or not anim.action_slot:
        raise ValueError("An active armature action is required")
    if (anim.use_tweak_mode or any(not t.mute for t in anim.nla_tracks)
            or anim.action_blend_type != 'REPLACE' or anim.action_influence != 1):
        raise ValueError("Use one full-strength Replace action without active NLA tracks")
    if anim.action.library or not rig.is_editable:
        raise ValueError("Use a local editable rig and action")
    if (bone.constraints and not (export_helper or inactive_hand)) or any(bone.lock_location) or bone.bone.use_connect:
        raise ValueError("Choose an unconstrained, disconnected control with unlocked location")
    path = bone.path_from_id("location")
    if any(fc.data_path == path for fc in anim.drivers):
        raise ValueError("Driven location is unsupported")
    curves = location_curves(anim.action, anim.action_slot, path)
    for fc in curves.values():
        if (fc.modifiers or fc.mute or fc.lock or fc.sampled_points or
                fc.extrapolation != 'CONSTANT' or not fc.keyframe_points or
                any(not float(k.co.x).is_integer() for k in fc.keyframe_points)):
            raise ValueError("Use editable whole-frame location keys with constant extrapolation and no modifiers")
        if max(end+1, fc.range()[1]) - min(start-1, fc.range()[0]) > 20000:
            raise ValueError("Location curve spans over 20,000 frames")
    return anim, path, curves


def sample(context, rig, name, start, end, correction):
    locations, targets = {}, {}
    for f in range(start - 1, end + 2):
        context.scene.frame_set(f)
        obj = rig.evaluated_get(context.evaluated_depsgraph_get())
        bone = obj.pose.bones[name]
        world = obj.matrix_world @ bone.matrix
        if f == start:
            anchor = world.translation.copy()
        if start <= f <= end:
            if correction is None:
                world.translation.xy = anchor.xy
            elif f in correction[0]:
                world.translation.xy = world.translation.xy + correction[0][f]
            local = obj.convert_space(pose_bone=bone, matrix=world,
                                      from_space='WORLD', to_space='LOCAL')
            locations[f] = local.translation.copy()
        else:
            locations[f] = bone.location.copy()
        targets[f] = world.translation.copy()
    return locations, targets


def bake(rig, path, originals, locations, dimensions=3):
    # Freeze the source's integer samples outside contact so auto handles cannot
    # change earlier or later poses. Replace only the selected channels.
    anim = rig.animation_data
    for axis in range(dimensions):
        source = originals.get(axis)
        start, end = min(locations), max(locations)
        if source:
            start = min(start, int(source.range()[0]))
            end = max(end, int(source.range()[1]))
        if source and all(abs(source.evaluate(f)-value[axis]) < 1e-7
                          for f, value in locations.items()):
            continue
        if not source and all(abs(value[axis]-locations[start][axis]) < 1e-7
                              for value in locations.values()):
            continue
        key_types = {int(k.co.x): k.type for k in source.keyframe_points} if source else {}
        fc = anim.action.fcurve_ensure_for_datablock(rig, path, index=axis)
        fc.keyframe_points.clear()
        points = fc.keyframe_points
        points.add(end - start + 1)
        for f, point in enumerate(points, start):
            value = locations[f][axis] if f in locations else source.evaluate(f)
            point.co = f, value
            point.interpolation = 'LINEAR'
            point.type = key_types.get(f, 'GENERATED')
        fc.update()
    anim.action.update_tag()
    rig.update_tag()


def lock(context, rig, bone, start, end, correction=None):
    anim, path, originals = validate(rig, bone, start, end)
    original, slot = anim.action, anim.action_slot
    slot_id, name = slot.identifier, bone.name
    scene = context.scene
    frame, sub = scene.frame_current, scene.frame_subframe
    copy = None
    try:
        locations, targets = sample(context, rig, name, start, end, correction)
        if correction and correction[3].protect:
            # Preserve the exact local pose on every location-keyed frame.
            for fc in originals.values():
                for k in fc.keyframe_points:
                    f = int(k.co.x)
                    if f in locations:
                        for axis, source in originals.items():
                            locations[f][axis] = source.evaluate(f)
        copy = original.copy()
        copy.name = original.name + " | Foot Lock"
        copy.use_fake_user = False
        anim.action = copy
        anim.action_slot = next(s for s in copy.slots if s.identifier == slot_id)
        bake(rig, path, originals, locations)
        for f, goal in targets.items():
            scene.frame_set(f)
            obj = rig.evaluated_get(context.evaluated_depsgraph_get())
            actual = obj.matrix_world @ obj.pose.bones[name].head
            error = (actual - goal).length
            if correction and f in correction[1]:
                from .contacts import points
                shifts, checks, samples, cfg = correction
                pivot = checks[f]
                marker = points(obj, name, cfg)[pivot]
                expected = samples[f][pivot].copy()
                expected.xy = expected.xy + shifts[f]
                if (marker - expected).length > 1e-5:
                    raise ValueError(f"{pivot.title()} did not follow the control at {f}. Check marker mapping")
            if not math.isfinite(error) or error > 1e-5:
                raise ValueError(f"Control missed target at frame {f}. Original action restored")
        original.use_fake_user = True
        return copy.name
    except Exception:
        if copy is not None:
            anim.action = original
            anim.action_slot = slot
            bpy.data.actions.remove(copy)
        raise
    finally:
        scene.frame_set(frame, subframe=sub)


class MOTION_OT_lock(bpy.types.Operator):
    bl_idname = "motion_tools.lock"
    bl_label = "Lock XY on Action Copy"
    bl_description = "Bake the active control's location at whole frames on a new action, keeping world height"
    bl_options = {'UNDO'}

    @classmethod
    def poll(cls, context):
        return context.mode == 'POSE' and context.active_pose_bone is not None

    def invoke(self, context, event):
        from . import measure
        scene = context.scene
        bone = context.active_pose_bone
        start, end = scene.motion_start, scene.motion_end
        try:
            validate(context.object, bone, start, end)
            self.peak, self.when = measure(context, context.object, bone.name, start, end)
        except ValueError as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}
        return context.window_manager.invoke_props_dialog(self, width=390,
                                                       confirm_text="Create Locked Copy")

    def draw(self, context):
        scene = context.scene
        layout = self.layout
        layout.label(text=f"{context.active_pose_bone.name}   |   Frames {scene.motion_start}–{scene.motion_end}")
        layout.label(text=f"Largest XY correction   {self.peak:.5f} BU at frame {self.when}")
        layout.label(text="Keep height and rotation. Pin XY to the start frame.")
        layout.label(text="The copy uses linear, whole-frame location keys")
        layout.label(text="across the control’s full keyed range.")

    def execute(self, context):
        scene = context.scene
        try:
            action = lock(context, context.object, context.active_pose_bone,
                          scene.motion_start, scene.motion_end)
        except (ValueError, RuntimeError) as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}
        context.window_manager.motion_result = ""
        self.report({'INFO'}, f"Locked on {action}. Undo to revert")
        return {'FINISHED'}
