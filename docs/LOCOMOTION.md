# Locomotion and continuous posing · 0.15.0

[Installable extension](../motion_tools-0.18.0.zip) · [Step walk](../Zero-Point-Locomotion.blend) · [Run](../Zero-Point-Run.blend) · [Half-speed comparison](gait-comparison.mp4)

## Frame 41

![Backward knees and raised arms compared with the corrected pose](frame-41.png)

The original terrain test moved the ankles past stationary knee pole targets. Both knees reversed even though the soles still touched the mesh. The hands also kept their sideways rest orientation. The new posture pass moves knee and elbow poles with the body, raises the pelvis within leg reach, swings the arms opposite the legs and aligns the wrists to the forearms. It rejects a backward knee bend during posture rebuilding.

## Recreate the walk

1. Install the ZIP through **Preferences → Add-ons → Install from Disk**. Open the step walk. **Walk | Locomotion** already contains the correction. Inspect frame 41 and play frames 1–65.
2. To run the tool, choose **Walk | Grounded** in the Action Editor. Select the armature and open **N → Motion Tools → Locomotion**. Enable **Already fitted to terrain** and select **Steps and incline**. For a new flat walk over stairs, use [Terrain and Foot Placement](TERRAIN.md) first.
3. Enable **Rebuild posture and arm swing**. This replaces the pelvis path, arm targets, hand rotations and pole animation on the preview copy. Turn it off for authored hand contacts or props. With it off, existing pole problems can remain. The original action is retained.
4. Click **Preview Locomotion**. **Show Draft** and **Show Correction** switch actions during playback. The landing buttons jump to detected contacts. **Keep Correction** activates the new action and retains both. **Discard** restores the draft.

![Preview and landing controls](gait-preview.png)

## Run and stride

Open the separate run scene for the flat 41-frame take. The steps are hidden. Compare **Run | Draft** with **Run | Corrected**. This synthetic example compresses the walk timing and introduces three flight intervals. It exercises the contact checks and does not establish realism against captured running.

For straight flat clips, set **Target speed** in Blender units per second. The tool estimates a scale from net horizontal center travel and duration, limited to 0.70–1.25. Zero selects manual stride scale. Scaling deliberately relocates footprints along the direction of travel. It keeps the same contact frames. On fitted terrain the scale must stay at 1.0. Scaling and body adjustments can be reduced together if a trial fails the checks. The displayed stride is the accepted value.

The solver smooths forward speed and transfers weight toward the stance foot. It reduces grounded balance adjustments on clips with airborne frames. Pelvis yaw follows the lead foot and the chest turns in opposition. The posture pass uses the ankle midpoint and leg reach to set the final body path. Use the full clip to avoid sharp changes at a partial bake boundary. The pass assumes Zero Point proportions, full IK, keyed root controls, upright forward travel and a static ground mesh where applicable.

## Continuous posing

Finish any preview and stop playback. In Pose Mode choose a hand, foot or body center in **Auto Pose**. Set **Frames per pose**, then choose **Drag to Pose**. Move the mouse and press **Space** to key and advance. Repeat without leaving the tool. **X**, **Y** and **Z** constrain movement. Click or press **Enter** to finish on one copy. **Escape** rolls back the sequence and returns to the starting frame. The [interactive test](../tests/pose_sequence_view.py) exercised both endings from frames 1, 5 and 9.

## Checks and limits

| Zero Point test | Walk | Run |
|---|---:|---:|
| Landing frames | 17, 33, 49, 65 | 13, 23, 33, 41 |
| Airborne frames | 0 | 9 |
| Outside current support | 54 → 46 | 30 → 30 |
| Current support excess in BU | 1.998 → 0.936 | 2.345 → 1.172 |
| Outside step path | 28 → 0 | 28 → 14 |
| Step path excess in BU | 0.144 → 0.000 | 0.580 → 0.086 |
| Peak IK target error in BU | 0.00007 | 0.00007 |

The current support check uses only contacting feet. The separate step path check extends that area to the next detected footprint. Both use the projected center of mass, skip frames without a support margin and report the square root of summed squared outside distances. A pass on the wider area cannot prove balance. Target error measures distance to the intended targets, including newly authored wrists. It does not measure animation quality. The next landing estimate extends the median of up to four recent step intervals and assumes alternating feet. It can be wrong at stops and cadence changes.

The [packaged tests](../tests/gait_package.py) check both knees and wrists at every integer frame, saved actions, speed control, contacts, failure recovery, discarded previews and multi-key posing. The [solver](../motion_tools/locomotion.py) and [posture pass](../motion_tools/stride_pose.py) run locally.

## Reproduce in Blender 5.2

Run from the project root. The demo generator replaces the two generated scenes. The interactive tests use dedicated windows and close them on completion.

```bash
export ALSOFT_DRIVERS=null
blender -b --factory-startup --command extension build --source-dir motion_tools --output-dir .
blender -b --factory-startup --command extension validate motion_tools-0.18.0.zip
blender -b --factory-startup -Y Zero-Point-Terrain.blend --python-exit-code 1 -P tests/gait_demo.py
blender -b --factory-startup -Y Zero-Point-Locomotion.blend --python-exit-code 1 -P tests/gait_package.py
blender --factory-startup --enable-event-simulate -Y -p 50 50 1200 900 "$PWD/Zero-Point-Auto-Pose.blend" -P "$PWD/tests/pose_sequence_view.py"
mkdir -p /tmp/mt15view
blender --factory-startup -Y -p 50 50 1400 940 "$PWD/Zero-Point-Locomotion.blend" -P "$PWD/tests/gait_view.py" -- /tmp/mt15view
bash tests/gait_video.sh /tmp/mt15view
python3 tests/release_kit.py
```
