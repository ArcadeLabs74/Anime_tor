# Zero Point motion library · 0.16.1

For the updated scene and checks see [Recorded motion 0.17.0](../docs/RECORDED.md). The table and playback links below describe the original 0.16.1 scene. Rebuilding generates the 0.17.0 scene.

Install [Motion Tools](../motion_tools-0.19.0.zip) from Blender 5.2 Preferences → Add-ons → Install from Disk. Open [Zero Point CMU Library](../Zero-Point-CMU-Library.blend), select the armature and press **N → Motion Tools → Motion Library**. Choose a recording and press Space. The selector changes the active action and timeline range. The scene opens on the walk. All 12 actions are editable and saved with the scene. Duplicate one before editing.

[Real-time walk and run preview](preview.mp4) · [Walk angles](walk.png) · [Run angles](run.png)

## Review status

The check evaluates upright Zero Point joint bends, wrist alignment and sudden reversals at integer frames. Warnings are retained in the action selector. A zero count does not guarantee a natural pose or fixed foot contact. Look for skating, particularly on turns, and review any hand contacts against your own props.

| CMU take | Description | Frames | Flagged frames |
|---|---|---:|---:|
| 02_01 | Walk | 83 | 0 |
| 02_03 | Run | 41 | 0 |
| 02_04 | Jump and balance | 118 | 0 |
| 13_10 | Jumping reach | 596 | 327 |
| 13_33 | Ladder climb | 372 | 61 |
| 13_35 | Climb three steps | 298 | 120 |
| 15_06 | Lean and reach | 898 | 0 |
| 16_08 | Run and stop | 57 | 0 |
| 16_17 | Walking left turn | 127 | 27 |
| 16_33 | Slow walk and stop | 69 | 0 |
| 49_18 | One-leg balance | 273 | 21 |
| 136_09 | Crouched walk | 280 | 0 |

[Frame-level warnings](baseline.json) and [motion comparison](benchmark.json) are included. The check assumes the character faces forward. A raised arm or a turn can trigger warnings. The climbs have no ladder or stair geometry. Treat the five flagged takes as drafts.

The walk and run were visually checked from three angles. The mean absolute difference from the original recording across the 5th, 50th and 95th percentiles of knee flexion was 4.27° walking and 7.76° running. Foot pitch differed by 12.93° and 14.19°. These summarize distributions, not per-frame agreement. The video follows the pelvis and repeats each take at 30 fps without blending loop boundaries.

## Source and reproduction

Motion data from the [Carnegie Mellon University Graphics Lab Motion Capture Database](https://mocap.cs.cmu.edu/), supported by NSF grant 0196217. The [conversion mirror](https://github.com/una-dinosauria/cmu-mocap) supplies the BVH files. [Sources and SHA-256 hashes](sources.json) identify the 12 files. Three were checked against prior benchmark hashes and nine were pinned on first download.

Run from the project root. The build replaces the generated library scene. Raw BVHs and processed NumPy tracks live locally in motion-library/raw and motion-library/tracks. Neither folder is needed for playback. The preprocessing step samples 30 Hz after skipping three initial frames. Retargeting maps pelvis and torso orientation, limb directions, pole controls and foot pitch to the Zero Point hierarchy. The walk and run include an artistic torso correction and static finger curl. This process does not train a model.

```bash
python3 motion-library/fetch.py
export ALSOFT_DRIVERS=null
blender -b --factory-startup -Y --python-exit-code 1 -P motion-library/prepare.py
blender -b --factory-startup -Y --python-exit-code 1 -P motion-library/build.py
bash motion-library/verify.sh
blender --factory-startup -Y -p 50 50 1200 900 "$PWD/Zero-Point-CMU-Library-017.blend" -P "$PWD/motion-library/view.py" -- /tmp/cmuchecked
bash motion-library/video.sh /tmp/cmuchecked
```
