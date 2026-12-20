# Terrain and landing response · Motion Tools 0.14.0

[Extension](../motion_tools-0.21.0.zip) · [Ramp scene](../Zero-Point-Ramp.blend) · [Half-speed video](ramp-comparison.mp4) · [Solver](../motion_tools/advanced.py)

## Try the ramp

1. In Blender 5.2, install the extension ZIP through **Preferences → Add-ons → Install from Disk**. Open the ramp scene and press Space. The saved action **Double jump | Ramp** plays two jumps up a 2.4% incline.
2. Stop playback. Select the armature and choose **Double jump | Draft** in the Action Editor. Start with flat animation each time. Applying terrain fitting to an already fitted action can double the height adjustment.
3. In the 3D View open **N → Motion Tools → Advanced Auto Physics**. Select frames 1–89. The demo has **Fit flat action to terrain** enabled, **Ramp** selected and **Ray range** set to 2 BU. Set the floor to the source ground level.
4. Click **Preview Range Correction** and allow a few seconds for sampling. Press Space. Switch between **Show Draft** and **Show Correction** during playback. Cyan traces the source center of mass and gold shows the preview. The corrected frame displays the contacting feet and predicted support margin when available.
5. Inspect the frames near takeoff and landing. Scroll in the panel for the frame shortcuts. **Keep Correction** activates the editable corrected copy and retains the source even if you are looking at the draft. **Discard** restores the source. Finish the comparison before editing keys. Recompute after changing settings or geometry.

![Advanced Auto Physics settings](ramp.png)

## How to tune it

**Velocity carry** sets the maximum horizontal response. The solver tries the requested value, half, one quarter and one eighth before trying weaker overall body responses. It compares adjacent horizontal center-of-mass velocities, contact pins, flight targets, collision depth and predicted balance. A flight correction that increases overall balance excess or the outside-frame count is rejected. Individual frames may still worsen.

**Spine counter-lean** rotates the lower spine against horizontal pelvis correction during a clip with a complete flight or terrain fitting. It needs four editable quaternion channels on spine_01. Locked or unsupported channels skip this adjustment. Set the slider to zero to retain authored spine rotation. The panel reports peak applied rotation and accepted carry.

**Plant speed** releases an anchor when a foot moves faster than the threshold during terrain fitting. The [terrain controls](TERRAIN.md) also set plant height, lock radius, knee limits, slope alignment and pelvis follow. Extend ray range if jumping feet lose the mesh. Use a separate static mesh covering both feet throughout the clip. Slopes over 45° are rejected. Turn terrain fitting off for the [flat-foot lock](ADVANCED.md).

![Preview of both trajectories and the checks](ramp-preview.png)

## Reading the results

**Frames passing** counts integer frames that pass the following checks. A frame fails once even if it has several issues.

- The predicted center stays inside the support area when a margin exists. Narrow contacts fail.
- The feet match the expected contact labels and sole penetration stays within 0.0006 Blender units (BU).
- The estimated center of mass stays within 0.001 BU of the target during detected flights.
- On flat locked plants, horizontal drift stays within 0.00065 BU.

These checks measure agreement with solver targets. They cannot judge acting quality or physical realism. The initial percentage can be very low for a flat draft on a ramp. For terrain, the score compares the original draft with the final preview, while the balance rows compare the terrain-fitted action before and after body compensation. Velocity gap compares the fitted arc before and after response. Balance excess combines negative support margins by taking the square root of their sum of squares.

| Zero Point clip | Passing frames | Outside support | Balance excess in BU |
|---|---:|---:|---:|
| Flat double jump | 3% → 94% | 10 → 5 | 0.548 → 0.540 |
| Ramp double jump | 0% → 94% | 9 → 5 | 0.543 → 0.533 |
| Step and slope walk | 3% → 22% | 54 → 51 | 1.998 → 1.723 |
| Stationary lean | 62% → 100% | 17 → 0 | 0.398 → 0.000 |

The flat double jump previously reached 0.620 BU of balance excess. The new solve accepts 6% carry and 1° counter-lean. The horizontal velocity gap improves from 2.39 to 2.36 BU/s, a smaller change than the previous 2.11 BU/s result. The ramp solve uses 0.92° counter-lean, verifies 110 planted foot samples and leaves five warnings.

The walk still needs manual review. The support prediction projects velocity over a simplified height estimate and can flag forward motion during a step. Ground height for that estimate uses the mean of twelve ray hits. Sole clearance uses each hit separately. The solver does not model friction, impact forces, moving platforms or angular momentum. Comparison switches between precomputed actions. It does not continuously solve during dragging.

## Reproduce

The [flat test](../tests/advanced_package.py) checks balance, residual slip, fallback strength and action recovery. The [ramp test](../tests/ramp_package.py) checks missing mesh coverage, sampled knee limits, terrain clearance, live switching, saved motion and the stepped walk. The [Blender UI test](../tests/ramp_view.py) switches actions during playback and closes its dedicated window. Tests used Blender 5.2.2 LTS.

Run from the project root. The demo command replaces the generated ramp scene.

```bash
export ALSOFT_DRIVERS=null
blender -b --factory-startup --command extension build --source-dir motion_tools --output-dir .
blender -b --factory-startup --command extension validate motion_tools-0.21.0.zip
blender -b --factory-startup -Y Zero-Point-Auto-Physics.blend --python-exit-code 1 -P tests/ramp_demo.py
blender -b --factory-startup -Y Zero-Point-Auto-Physics.blend --python-exit-code 1 -P tests/advanced_package.py
blender -b --factory-startup -Y Zero-Point-Ramp.blend --python-exit-code 1 -P tests/ramp_package.py
mkdir -p /tmp/mt14view
blender --factory-startup -Y -p 50 50 1400 940 "$PWD/Zero-Point-Ramp.blend" -P "$PWD/tests/ramp_view.py" -- /tmp/mt14view
bash tests/ramp_video.sh /tmp/mt14view
python3 tests/release_kit.py
```
