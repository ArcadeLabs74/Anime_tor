# Advanced Auto Pose · Motion Tools 0.21.0

[Watch the five poses](multi-pose.mp4) · [Open the Blender demo](../Zero-Point-Multi-Pose.blend) · [Install the extension](../motion_tools-0.21.0.zip)

## Try a step and reach

1. Open the demo in Blender 5.2 and press Space to play. The video marks moving targets in green and pins in gold. The Blender file has editable keys and timeline markers.
2. Install the extension ZIP from disk. Stop at frame 1 with Zero Point selected in Pose or Object mode. Press N in the viewport and open **Motion Tools → Advanced Auto Pose**.
3. Click **Step + reach**. The left foot and right hand move together. The right foot and left hand stay in place. Choose **Preview pose on copy** and orbit to inspect it.
4. Choose **Discard** to return to the original frame and action, or **Keep pose** to retain the edited copy. Finish this preview before starting another tool or switching actions.

The demo action **Pose | Five edits** has keys every frame. For a fresh pose on a stationary character, switch to **Pose | Neutral** in the Action Editor. Changes to a single key can affect interpolation around that frame.

![The six independent targets and joint settings in the Blender sidebar](multi-pose-panel.png)

## Choose what moves

**Both hands** sets up a reach with both feet pinned. **Pin feet** resets all six modes and offsets, leaving both feet pinned and the other points free to follow. Presets leave the joint settings unchanged.

| Mode | Effect at the frame you preview |
|---|---|
| Follow | Allow the point to move with the body. |
| Pin | Hold the point at its current position. |
| Move | Enter an XYZ offset along world axes. |
| World pin | Click the pushpin icon to capture a position. Preview on another frame to return the point to that coordinate. |
| Object | Use a separate object's world origin. An Empty makes a convenient target. |

Pins constrain positions. Hands and feet use the wrist and ankle ends of the IK chains. Body uses the center-of-gravity control. Head uses the base of the head bone. World pins and objects are sampled each time you solve. They do not create tracking constraints during playback.

**Body follow** and **Spine lean** control how much the torso participates in a reach. Elbow and knee settings cap the resulting bend, measured from straight. Spine and neck settings cap changes from the input pose. Try reducing the offset or freeing one pin when targets conflict. The solver limits body translation to 0.40 rig units.

## Scope and checks

Use an editable Zero Point rig with working arm and leg IK, a single full-strength local action, no active NLA tracks and an integer frame. The [solver](../motion_tools/multipose.py) combines pelvis translation with spine and neck rotation, estimates limb reach from bone lengths and bend limits, then checks Blender's evaluated joints, target errors and floor clearance. It does not simulate balance or collisions. A rejected solve restores the action and removes its temporary copy.

The [package check](../tests/pose21_package.py) reopened the saved demo in Blender 5.2.2. It checked target positions on 225 frames and pins, sole clearance and joint continuity at 449 samples including half frames. All targets were within 0.000036 Blender units and pins within 0.000003. The smallest sampled sole height was 0.000075 above the floor. The acceptance threshold for each constrained point is 0.0005 Blender units.

Tests also covered captured anchors, object targets, a free foot, an independent head pin, rejected limits, locked channels, missing object targets, edits during preview, sparse actions and discard. The [window test](../tests/pose21_view.py) opened the sidebar, previewed the step and discarded it. Interactive undo and redo remain untested.

[Detailed measurements](pose21-results.json) · [Live Cascadeur comparison](../evidence/POSE21.md)

## Reproduce from the project root

Run the package test against the included ZIP and scene.

```sh
blender -b --factory-startup -Y --python-exit-code 1 -P tests/pose21_package.py
```

To regenerate the scene and video, run the commands below with Blender 5.2, FFmpeg with libass and DejaVu Sans installed. These replace the demo and video. The demo generator samples a series of single-frame solves, holds each pose, then reverses the samples.

```sh
blender -b --factory-startup -Y --python-exit-code 1 -P tests/pose21_demo.py -- /tmp/pose21
blender -b --factory-startup -Y Zero-Point-Multi-Pose.blend --python-exit-code 1 -P tests/pose21_video.py -- /tmp/pose21
```
