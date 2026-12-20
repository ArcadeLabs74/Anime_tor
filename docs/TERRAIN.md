# Ground-aware walking · Motion Tools 0.10.0

The legacy walk has fixed knee poles and sideways wrists. Open the [repaired walk](../Zero-Point-Locomotion.blend) or apply [Locomotion](LOCOMOTION.md) after fitting the feet.


Install [the extension](../motion_tools-0.21.0.zip) via Preferences → Add-ons → Install from Disk. Open [Zero Point Terrain](../Zero-Point-Terrain.blend). The file contains a new walk on the 79-bone Zero Point rig, two 0.055 BU steps and a 10% incline. BU means Blender units.

![Zero Point moving up the stairs](terrain.png)

## Try the correction

1. Play **Walk | Grounded** with Space. Scrub frames 17, 33, 49 and 65 to inspect successive landings.
2. With the armature selected, switch the Dope Sheet to Action Editor. Choose **Walk | Flat** to see the original feet intersect the raised ground.
3. In the 3D View press **N → Motion Tools → Terrain and Foot Placement**. Keep **Steps and incline**, frames **1–65** and source floor **0**.
4. **Check Terrain Fit** evaluates and removes a trial action. Read the result in Blender’s status report. **Fit on Action Copy** runs the same checks and selects the new action. Switch back to the flat take to try different settings. Reapplying to the grounded take would add height again.

For your own clip, start with a flat-ground walk and full-strength arm and leg IK. Use a separate mesh, unlocked quaternion foot controls and a local single-layer Replace action with editable whole-frame keys. Disable active NLA tracks. The frame range and source floor are shared with Auto Physics. The older support, balance and floor collision tools assume a horizontal plane, so their contact labels can be misleading on raised terrain. The demo disables that overlay.

| Setting | How to tune it |
|---|---|
| Ray range | Default 0.6 BU. Cover the vertical gap from the soles to the ground. Avoid overhead geometry in the ray path. |
| Plant height | Within 0.018 BU of the source floor, the lowest sole sample counts as planted. Reduce for low shuffles. |
| Plant lock radius | The ankle keeps its first stance XY until it lifts or moves beyond 0.035 BU. Set zero to allow sliding. |
| Align to slope | Uses the normal below the foot center, fading out as the foot lifts. Turn off to retain the authored orientation. |
| Body follow and pelvis limit | Default 85% of the average terrain adjustment with a 0.32 BU vertical limit. Limb reach may override follow. |
| Knee limits | Defaults to 6–145 degrees of bend, where straight is zero. A fit with no shared feasible height is rejected. |

## What gets checked

The [solver](../motion_tools/terrain.py) casts vertical rays on the evaluated mesh under six sole points per foot. The highest required lift keeps the sampled sole above the surface. Between consecutive stance frames it interpolates terrain heights during swing, subject to the sampled ground. A five-frame weighted average smooths body follow. The pelvis height must satisfy the intersection of both arm and leg reach intervals. The source wrist paths stay fixed. Knee angles, evaluated endpoints and sole heights are measured again on the action copy. Missing terrain, a sampled normal steeper than 45 degrees or an unreachable target can reject a fit.

The tool bakes COG location and foot location and rotation at whole frames, with guard keys immediately outside the range. Check the transitions and subframes visually. Six samples cannot detect every mesh intersection. A step edge can leave part of the shoe unsupported. This pass adjusts an existing walk vertically. It does not plan a route, solve toe roll independently, track moving platforms or guarantee dynamic balance. It supports Zero Point, not arbitrary armature mappings.

## More than one obstacle

Use **Balance and Collisions → More boxes** to choose a collection of prop meshes. The individual **Box obstacle** is optional and is counted once if also in the collection. Exclude the character and terrain. Scan and choose one wrist using the [clearance workflow](DYNAMICS.md). The solver tries six common directions against the relevant world-axis bounds and checks the whole collection afterward. Opposing obstacles may require changing the pose. This pass operates separately from terrain fitting.

## Release checks

Blender 5.2.2 LTS verified 70 planted foot samples across 65 frames. Peak wrist or ankle target error was 0.000083 BU against a 0.0005 BU limit. Peak pelvis shift was 0.12136 BU. The [terrain test](../tests/terrain_package.py) reopened the saved result, compared a new solve, checked slope alignment and stance, and forced a missing ray and a failed trial to exercise rollback. The [obstacle test](../tests/balance_package.py) cleared four left hand and forearm intervals on two overlapping boxes. The previous single-box right-hand case also passed.

[REA’s Ghidra 12.1.2 report](../evidence/fix-foot-rea.json) identifies the installed Cascadeur foot module. It provides static artifact evidence only. The terrain algorithm and test walk were developed independently.

Run from the extracted kit. The final two optional commands regenerate the demo and overwrite its screenshot. Save custom edits first.

```bash
blender -b --factory-startup --command extension build --source-dir motion_tools --output-dir .
blender -b --factory-startup --command extension validate motion_tools-0.21.0.zip
blender -b --factory-startup -Y Zero-Point-Terrain.blend --python-exit-code 1 -P tests/terrain_package.py
blender -b --factory-startup -Y Zero-Point-Balance.blend --python-exit-code 1 -P tests/balance_package.py
blender -b --factory-startup -Y Zero-Point-Terrain.blend --python-exit-code 1 -P tests/proposal_package.py
blender -b --factory-startup -Y Zero-Point-Balance.blend --python-exit-code 1 -P tests/terrain_demo.py
blender --factory-startup -Y -p 50 50 1400 940 "$PWD/Zero-Point-Terrain.blend" -P "$PWD/tests/terrain_view.py"
```
