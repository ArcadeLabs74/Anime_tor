# Advanced Auto Physics · 0.13.0

For 0.14.0 see [terrain and adaptive response](RAMP.md). The saved flat demo and results below describe 0.13.0. Regenerating the demo uses the current solver.

[Extension](../motion_tools-0.21.0.zip) · [Double jump](../Zero-Point-Auto-Physics.blend) · [Half-speed comparison](jump-comparison.mp4)

## Try the two jumps

1. In Blender 5.2, install the extension ZIP from **Preferences → Add-ons → Install from Disk**. Open the double jump file. Press Space to see **Double jump | Corrected**.
2. Select the armature and switch to **Double jump | Draft** in the Action Editor. Open **N → Motion Tools → Advanced Auto Physics** in the 3D View.
3. Choose **Timeline** for frames 1–89. Check the floor height. Leave the other controls at their defaults and click **Preview Range Correction**. The tool samples the entire range before showing an editable copy.
4. Scrub the motion. Cyan traces the original estimated center of mass and gold traces the preview. Use the takeoff and landing buttons to inspect frames 13, 31, 57 and 75. Look at knee compression on the next few frames.
5. Choose **Discard Preview** to return to the draft or **Keep Editable Action** to retain both actions. Finish the preview before changing actions or starting Inbetween Poses.

![Settings for range correction](advanced.png)

## Tune the motion

- **Fit all complete flights** uses the scene frame rate, gravity and Auto Physics mass settings. Include a grounded frame on both sides of each jump. At least three consecutive airborne samples are required by default. A partial jump gets no arc fit.
- **Velocity carry** blends some horizontal flight velocity into the grounded frames near each transition. Reduce it if the body leans too far. **Landing compression** adds downward motion after landing. **Response frames** and **Response limit** control the duration and cap each pulse. Set both carry and compression to zero to isolate the arc and stance correction.
- **Lock flat feet** checks six sole points per foot over at least three frames. Default limits are 0.045 Blender units (BU) of horizontal drift and 0.45 BU/s. Lower them for intentional slides. The solver skips turns, rolling toes and fast steps. Use [Terrain and Foot Placement](TERRAIN.md) for slopes.
- **Transfer weight** uses the support prediction and reach limits from [Balance and Collisions](DYNAMICS.md). It can also run on a grounded clip. Body response reports the accepted fraction of the proposed correction. The solver tries 100%, 50%, 25% and 12.5%. At 0% only verified arc or foot changes can remain.

![Preview with both trajectories and measurements](advanced-preview.png)

## What improved on Zero Point

The [demo generator](../tests/advanced_demo.py) repeats a 45-frame jump with a shared stance frame and introduces controlled sideways drift. These results describe a synthetic test at 30 fps.

| Measurement | Reference | Preview |
|---|---:|---:|
| Maximum horizontal slip across six flat plants | 0.02200 BU | 0.00001 BU |
| Horizontal velocity gap at the four transitions | 2.39 BU/s after arc fitting | 2.11 BU/s after body response |
| Frames outside predicted support | 10 | 5 |
| Combined balance excess | 0.548 BU | 0.620 BU |
| Separate grounded lean example, frames outside support | 17 | 0 |

The largest flight translation was 0.244 BU. Velocity gap is the root mean square of incoming versus outgoing horizontal velocity differences. Balance excess is the square root of the sum of squared distances outside predicted support. Lower is better for both. The remaining warnings at frames 13, 31, 57, 75 and 86 include deeper excursions near the jumps. The support estimate uses adjacent samples, including airborne motion at the boundaries. Review those poses even when the warning count falls.

## Scope and verification

The [solver](../motion_tools/advanced.py) targets the Zero Point controls with full limb IK and keyed location channels. It samples 3–601 frames on a flat floor, fits constant horizontal velocity and ballistic height, and bakes translations on an action copy. This is a kinematic approximation. It does not simulate impulses, friction or angular momentum. Check playback between integer frames and at both ends of any cropped range.

Checks cover endpoint mass centers, foot contact labels, sole clearance, planted drift, grounded wrist and ankle pins, sampled collision depth, new grounded balance warnings away from flight boundaries and flight targets. The [archive test](../tests/advanced_package.py) also checks partial jumps, failed verification, no-op rejection, subframe restoration, action counts, discard, keep and agreement with the saved demo.

Run from the project root. The first command regenerates and replaces the demo. The interactive capture closes its dedicated Blender window.

```bash
export ALSOFT_DRIVERS=null
blender -b --factory-startup -Y Zero-Point-Jump.blend --python-exit-code 1 -P tests/advanced_demo.py
blender -b --factory-startup --command extension build --source-dir motion_tools --output-dir .
blender -b --factory-startup --command extension validate motion_tools-0.21.0.zip
blender -b --factory-startup -Y Zero-Point-Auto-Physics.blend --python-exit-code 1 -P tests/advanced_package.py
mkdir -p /tmp/mt13view
blender --factory-startup -Y -p 50 50 1400 940 "$PWD/Zero-Point-Auto-Physics.blend" -P "$PWD/tests/advanced_view.py" -- /tmp/mt13view
bash tests/jump_video.sh /tmp/mt13view
python3 tests/release_kit.py
```
