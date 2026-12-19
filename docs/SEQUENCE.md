# Motion Sequence · 0.19.0

[Watch the 6.37 second preview](sequence.mp4) · [Open the editable scene](../Zero-Point-Sequence.blend) · [Install the extension](../motion_tools-0.19.0.zip)

## Build a take

1. Open the demo and press Space. The baked action plays without the extension. The camera follows the root, so longer combinations stay in view. The video uses a separate eased camera move.
2. In Blender 5.2 choose **Preferences → Add-ons → Install from Disk**, select the extension ZIP and enable Motion Tools. Keep the armature selected. Open **N → Motion Tools → Motion Sequence** in the 3D View.
3. Load the preset to restore the example. Change each dropdown, use the arrows to reorder clips, remove a clip with × or choose **Add motion**. Start with Walk, Run or Jump. Jump includes takeoff, flight, landing and recovery. Stop settles into a standing pose and holds it. The sequence can contain one to eight clips.
4. Choose **Transition frames** from 6 to 15. This measures the interval between the outgoing and incoming poses. Nine frames gives eight new poses between them. **Stop frames** sets the hold from 2 to 90 frames.
5. Click **Build Sequence on New Action**. The action starts at frame 1. Playback and physics ranges fit the result and the preview range is disabled. Press Space or use the frame buttons under **Review current action**. Each boundary is a pose marker on the new action.
6. Select the previous action in the Action Editor to return to it. Every build starts from the bundled clips. Manual changes on a prior action stay on that action. To edit the rig in the demo, leave Camera View with Numpad 0 and turn on Show Overlays if hidden.

## Where to look

| Frames | Motion |
|---|---|
| 1–65 | Walk on level ground |
| 66–73 | Weight shifts to the right heel and the trailing foot lifts |
| 74–112 | Run, starting at source frame 3 |
| 113–120 | The trailing foot steps in for a two-foot takeoff |
| 121–133 | Jump preparation and push-off |
| 134–150 | Both feet clear the floor |
| 151–165 | Landing, compression and recovery |
| 166–173 | Transition into the stationary hold |
| 174–191 | Stop |

The example uses the original Zero Point proportions, identity armature transform, full arm and leg IK, a level floor at Z = 0, forward movement along −Y and 30 fps. Disable follow constraints, finish other previews and use a local full-strength action without active NLA tracks. The extension checks those conditions. It does not inspect the surrounding scenery for obstacles. Use the separate terrain tools for steps and slopes.

## How the joins work

[Clip extraction](../tests/sequence_clips.py) rebuilds the flat walk from Walk | Flat using the posture and coordinated motion passes. It samples the coordinated run and gravity-corrected jump from the 0.18 examples. The compressed data is local to the extension. The twelve CMU library takes and arbitrary imported actions are outside this sequencer's input set.

[The sequencer](../motion_tools/sequence.py) composes root-relative controls in armature space and narrows the jump stance by 0.03 Blender units on each side to match the gait clips. It aligns the incoming right heel to the outgoing heel along the travel axis. Consecutive gaits skip two incoming start frames to avoid a second toe tap. Body velocity at the boundary shapes the interpolation. A lifted toe path and rotation around the support heel preserve contact through the blend. Rotations follow the shorter quaternion arc. Forward body travel is factored onto the root and the remaining controls are converted back to local coordinates.

The result uses generated linear keys on whole frames. Stop after a jump holds the recovered pose. A run into a jump includes a gathering step and a standing jump. The tool does not simulate an uninterrupted running leap. It does not solve turning, moving supports, general collision avoidance or prop contacts. Review the arms, knees and changes in speed before approving a shot.

## Checks and comparison

The [packaged test](../tests/sequence_package.py) reopened the demo in Blender 5.2.2, regenerated 222 curves, checked the source keys and forced a failed trial to confirm that it restored the action, slot and time. It also checked the list controls, bad inputs, joint limits, a stationary finish and nine combinations of clips and blend durations. The tests ran in background mode. Interactive undo was not exercised.

The [results](sequence-results.json) show 4.53223 Blender units of net travel. At the demo's metre scale, the largest horizontal movement of a sole sample within 3 mm of the floor on consecutive half frames was 0.36 mm. The lowest sole sample was 0.26 mm below the plane. These are sampled measurements, not cumulative sliding over a plant. The build checks every whole frame for missed limb targets, joint violations, sole penetration and contact movement. The half-frame report covers the preset.

The [REA investigation](../evidence/SEQUENCE.md) identifies relevant Cascadeur tools and lists the remaining side-by-side checks. The [Blender baseline](../evidence/sequence-blender.csv) records 381 whole and half frames with root, pelvis, COG, wrist and heel/toe positions in Blender units. Heel and toe columns are midpoints of each pair of edge samples. The drift test evaluates the individual edge samples. No live Cascadeur result has been measured against this file.

## Reproduce

Run from the project root. The commands rebuild the bundled samples, ZIP, demo, video and reports. Omit the arguments after the demo script to skip rendering.

```bash
export ALSOFT_DRIVERS=null
blender -b --factory-startup -Y --python-exit-code 1 -P tests/sequence_clips.py
blender -b --factory-startup --command extension build --source-dir motion_tools --output-dir .
blender -b --factory-startup --command extension validate motion_tools-0.19.0.zip
blender -b --factory-startup -Y --python-exit-code 1 -P tests/sequence_demo.py -- /tmp/sequence19
bash tests/sequence_video.sh /tmp/sequence19
blender -b --factory-startup -Y --python-exit-code 1 -P tests/sequence_package.py
python3 tests/release_kit.py
```
