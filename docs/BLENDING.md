# Motion Blend · 0.20.0

[Watch both examples](blend.mp4) · [Open the Blender demo](../Zero-Point-Blend.blend) · [Install the add-on](../motion_tools-0.21.0.zip)

## Play and edit

Open the demo in Blender 5.2 and press Space. The baked animation plays without installing anything. The first action accelerates from a walk into a run and stops. For the other take select **Blend | Walk + Left turn + Slow stop** in the Action Editor and set the end frame to 220.

Install the extension with **Preferences → Add-ons → Install from Disk**, select the armature and open **N → Motion Tools → Motion Blend**. Load either recipe and click **Blend on New Action**. This sets the playback and physics ranges to the output, disables the preview range and returns to frame 1. The join buttons go to the start of each overlap. They show the support foot and total alignment rotation, including any turn you requested.

### Make a custom transition

1. Choose two to eight actions from the scene. **Add active action** adds a row. Replace its action with the dropdown, reorder with the arrows and remove with ×. The demo includes all [12 CMU recordings](../motion-library/README.md).
2. Enable **Trim** to limit an input to a whole-frame range. **Search frames** allows extra trimming around a join to match the foot phase. Use zero to keep the selected input boundaries. Adjacent actions share the overlap frames.
3. Set **Overlap** on the incoming clip to 4–30 frames. A middle clip must have enough frames for its entry and exit. **Ease in** and **Ease out** adjust the slopes of the blend weight at either end. Two zeros make a linear blend. Two ones give a smoothstep curve.
4. Leave **Pivot** on Auto to match support by pose, foot height and speed, or require a left or right pivot. Auto can align the body when no common foot is available. **Turn** adds up to 90° either way relative to the matched pelvis heading. A captured turn already contains direction changes, so try it at zero first.
5. **Lock flat-floor contacts** limits horizontal movement and foot spin across the take. Turn it off to preserve intentional sliding. Vertical floor clearance and leg reach checks stay active. Inspect raised feet and hand contacts, especially on climbs. The demo has no ladder or stairs.
6. **Blend on New Action** creates editable curves and pose markers. Select the prior action to return to it. Rebuilding uses the clips in the list. Manual edits to an earlier result stay with that action.

## Compatibility and measurements

Use the original, unscaled Zero Point rig at 30 fps on a level floor at Z = 0, with full arm and leg IK, independent targets, no active NLA and no unfinished previews. Actions need one slot, one layer and one strip, matching keyed pose channels, complete IK, pole and COG locations, and quaternion rotations. The selector screens for the location controls. The build checks the remaining channels. Modifiers, driven channels and other skeletons are unsupported. Use 4–1,500 input frames per clip and up to 5,000 in total.

| Demo | Frames | Overlaps | Unlocked | Locked |
|---|---:|---|---:|---:|
| Walk → Run → Sudden stop | 134 | 69–77 L, 81–89 R | 12.617 mm | 0.0093 mm |
| Walk → Left turn → Slow stop | 220 | 64–72 L, 159–167 R | 64.275 mm | 0.0174 mm |

The last two columns show the largest horizontal displacement between consecutive half frames during either overlap. The same sole sample must be within 3 mm of the floor at both times. Samples are taken at the two edges of the heel, forefoot and toe. These values measure individual steps at the demo's metre scale. They do not measure accumulated drift, visual naturalness or agreement with the original performance. Across each full locked demo the largest measured step was 0.039 mm or less. The minimum sampled floor height was −0.337 mm or higher.

The [Blender 5.2.2 tests](../tests/blend_package.py) regenerated both saved actions from the ZIP, checked whole and half frames, joined the walk to each of the 12 recordings, exercised a renamed edited clip with a manual turn, and tested failed-build rollback. The 12 pair checks cover each join. They do not cover all ordered combinations or every frame outside those joins. Interactive undo and installation through the UI remain untested. See [measurements](blend-results.json) and the [live Cascadeur interval test](../evidence/BLENDING.md).

## Rebuild

Run from the project root with Blender 5.2, Python 3 and FFmpeg. The demo script replaces the example file. Omit the final two arguments to skip rendering. The package test compares against stored Cascadeur samples and writes the measured JSON. It runs offline.

```bash
export ALSOFT_DRIVERS=null
blender -b --factory-startup --command extension build --source-dir motion_tools --output-dir .
blender -b --factory-startup --command extension validate motion_tools-0.21.0.zip
blender -b --factory-startup -Y --python-exit-code 1 -P tests/blend_demo.py -- /tmp/blend20
python3 tests/blend_video.py /tmp/blend20
blender -b --factory-startup -Y --python-exit-code 1 -P tests/blend_package.py
python3 tests/release_kit.py
```
