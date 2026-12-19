# Motion trajectories · 0.4.0

[Start here](../README.md) · [Implementation and tests](DEVELOPMENT.md) · [Reference evidence](../evidence/TRAJECTORY.md)

A trajectory shows where a point travels over time. Close dots indicate slower motion when the markers are evenly spaced. Wider gaps indicate faster motion. A corner may be a deliberate impact or an abrupt change worth reviewing.

![Blender showing the practice step, original orange trajectories, corrected mint and blue paths and peak change button](viewport.png)

## Compare the sliding step in about a minute

1. Install [the extension ZIP](../motion_tools-0.19.0.zip) using Blender Preferences → Add-ons → menu → Install from Disk. Enable Motion Tools. If replacing an older version, restart Blender before testing.
2. Open [Footwork.blend](../Footwork.blend). The shoe has one selected control called Foot IK. Stop playback. In the 3D View press **N**, select **Motion Tools**, and open **Motion Trajectory**.
3. Choose **Head and tail**, leave **Custom range** off, then click **Show Path**. For the screenshot above, set **Marker spacing** to 6. Choose **Pin as Reference** before editing. Amber may be hidden where the paths coincide.
4. In **Foot Contact**, choose **Find Foot Contacts**. Keep the heel at frames 8–24 and toe at 36–52 checked. Leave key protection off and choose **Lock Selected Plants on Copy**.
5. Return to **Motion Trajectory** and choose **Refresh Path**. The amber line follows the old action. The other lines follow the new one. Click the **Peak** row to inspect the largest change. In the tested scene this was 0.2000 Blender units at frame 24. The value measures how far the fix moved the point. It does not measure residual slipping.
6. Scrub across the two contact spans. Notice how dots gather on the planted endpoint. **Clear** removes the drawing and reference. It leaves both actions intact.

## Read the overlay

| Display | Meaning |
|---|---|
| Mint | First track, either object origin, bone head or tail |
| Blue | Second track, either the tail or the parent head |
| Pale crossbars | Endpoints at the same marker time. Toggle **Connect pairs** to hide them |
| Amber | Pinned snapshot for the same target and track choice |
| White dot | Position at the current integer frame inside the sampled range |
| Frame labels | Frame numbers on the first track. Crowded labels are skipped, prioritizing the current frame |
| Travel | Sum of distances between successive first-track samples, in Blender units |
| Peak | Largest world-space distance between corresponding samples across both tracks over their shared frames |

### Choose a target and time range

Use Object Mode for an object's origin. Use Pose Mode for the active bone. **Head and parent** follows two world-space points. To see the parent separately, select the parent and refresh. A root bone has no parent track.

The default range is the preview range when enabled, otherwise the scene range. **Custom range** overrides both. Endpoints are inclusive. Sampling can take time on heavy rigs, so start with a short range. The previous frame and subframe are restored even on sampling failure.

**Marker spacing** controls dot and crossbar frequency. All whole frames contribute to travel and peak calculations. **Key markers only** shows integer transform keys from the active action for the selected target. Keys on parents, constraints, drivers or NLA strips can move the target without producing a dot. **Previous Key** and **Next Key** wrap at the ends of the captured range.

### Edit a pose

1. Capture a pose bone path. Pin the reference and jump to a key, or scrub to any whole frame within the captured range.
2. Choose **Offset Current Pose on Copy**. Enter X, Y and Z distances in world space. Try a small positive Z offset on frame 30 of the practice step.
3. Choose **Key on Copy**. The tool inserts a local location key on a duplicate action and refreshes the snapshot. The control translates as a unit, even when viewing just its tail. Blender interpolates the surrounding frames, so inspect the approach and departure.
4. Use Undo immediately to revert or select the original in the Action Editor. A fake user retains it on save. Each accepted edit makes a separate action. For many changes, edit directly in Blender and use **Refresh Path**.

The offset operator requires a freely translatable pose control and the simple action setup described in [the foot guide](../README.md). Object Mode supports inspection only. There is no point dragging, tangent manipulation, automatic smoothing or rotation editing in this release.

## Troubleshooting

| Symptom | Check |
|---|---|
| Path disappeared | Enable Viewport Overlays and Show overlay. Reselect the same active control. Reload, undo and redo clear the session cache. Capture again |
| Old line after changing a pose | Click Refresh Path. Playback moves the white indicator through stored positions |
| Reference lost | Capturing a different object, bone or track replaces the reference. One comparison is held per scene |
| Peak unavailable | Pin, change the animation and refresh the same target over overlapping ranges |
| No key buttons | Check the active action for integer transform keys on the selected target |
| Cannot edit | Use Pose Mode, refresh the target and range, select a whole frame inside the range and check location locks, constraints and NLA |
| Sidebar hides the arc | Pan the viewport with Shift + middle mouse or zoom out |
| Nothing in the render | The drawing is a viewport overlay. The keyed animation renders normally |

Snapshots are held in memory. They create no helper meshes and are not saved in the blend file. Overlay lines draw through geometry. Frame labels can overlap other UI and are capped at 80 visible labels. Paths are straight segments between evaluated whole frames, so subframe overshoot can be missed.
