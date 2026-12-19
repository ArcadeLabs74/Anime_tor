# Auto Physics · Motion Tools 0.8.0

[Blender extension](../motion_tools-0.18.0.zip) · [Jump practice file](../Zero-Point-Jump.blend) · [Math, source and verification](PHYSICS_ENGINE.md) · [Other tools](../README.md)

**Use the support display to inspect a pose. Use the jump tool only between takeoff and landing.** The first tool measures the pose. The second moves the whole character through the air while keeping the limb animation.

## Play the finished jump

1. In Blender 5.2 choose Preferences → Add-ons → menu → Install from Disk. Choose the extension ZIP, enable Motion Tools and restart Blender if updating from an older version. The larger project kit contains the extension ZIP and practice files.
2. Open **Zero-Point-Jump.blend**. It uses the original 79-bone character. Leave embedded scripts disabled. Press Space to watch **Jump | Gravity corrected**, the active 45-frame action. It plays without the extension.
3. Stop playback. Select the armature or a bound mesh, press N over the 3D View, then open **Motion Tools → Auto Physics**. The overlay needs Viewport Overlays enabled.
4. Inspect frame 8 for the crouch, 13 for takeoff, 22 for the peak, 31 for touchdown and 35 for the landing crouch. The final frame is 45.

## Compare and correct the draft

![Draft jump in Blender with cyan sampled center of mass and gold ballistic target](jump.png)

1. Select the armature. Change an editor to **Dope Sheet**, then select **Action Editor** from its mode menu. In the action picker choose **Jump | Draft**. Applying the correction to the already corrected action will report that it follows the arc.
2. Enter **Start 13** and **End 31**. These are the two contact frames bounding flight. Leave Scene gravity enabled. Click **Preview Jump**. The cyan line is the draft mass path. Gold is the target path. The dots mark the endpoints and the continuous apex.
3. The demo should report 0.600 s in flight, apex height 1.510 BU at frame 21.86, and a maximum shift of 0.244 BU. Height is measured from world Z zero. The largest shift is a 3D distance.
4. Choose **Apply Flight on Copy** to create a new action or **Clear Preview** to discard the preview. The original action is retained. Preview again on the corrected copy to check the residual. The trajectory and ghost tools have independent caches, so refresh those after editing.
5. To reproduce the translucent figures in the screenshot, use **Ghost Poses → Capture Ghosts → Two frames**, A 13, B 31, Visual spacing 0, Opacity 0.32. The screenshot hides bone overlays for readability. These figures are optional.

**Do not apply a jump to the full 1–45 timeline.** The solver treats every interior frame as airborne, including feet you intended to keep on the floor. Use the full range for a support scan only.

## Read balance and contacts

![Support scan at the crouch, with weighted segment markers, ground projection and foot support polygon](support.png)

Enable **Mass and support**. The large marker is the estimated center of mass. The vertical line ends at its projection onto the floor. **Segment points** reveals the 14 smaller sample markers. **Timeline** copies the preview range or scene range. **Set start** and **Set end** use the playhead. Select **Scan Support** over 1–45 and click an interval row to jump to its first frame.

| Readout | Interpretation |
|---|---|
| Inside support · green | Projected mass center lies inside the polygon of sole contacts. Positive margin gives distance to the nearest edge |
| Outside support · red | Projection lies beyond the polygon. The negative margin measures distance back to it |
| Narrow contact · gold | Contact points form only a line or point. No area margin can be computed |
| No contact · white | No sampled foot point is in the floor band. This can be intentional flight |
| Below floor · red | At least one sample lies below the bottom of the tolerance band. Inspect the floor or pose |

L and R identify the sides with samples in range. In the demo, both feet support the character on 1–13 and 31–45. Frames 14–30 show no contact. A support scan also draws the sampled mass path. Clearing a preview leaves the live marker enabled. Turn off **Mass and support** to hide the drawing.

### Settings and caveats

- **Floor Z** is the height of a stationary horizontal plane. **Contact band** is the tolerance above and below it, initially 0.025 BU. **Foot width** is in the rig's rest coordinates, initially 0.10. Tune these before interpreting a new clip.
- **Floor and weights** also contains the relative contribution of each body segment. A paired value applies to each side. Values are normalized. These artistic estimates do not account for a carried weapon, backpack or other load.
- **Scene gravity** reads enabled, downward Z gravity in Blender units per second squared. Disable it to specify metres per second squared using the scene length scale. Check FPS and unit settings when working with imported scenes.
- A static margin is a geometric cue. A moving character can deliberately travel outside the support polygon. The display does not predict a fall or automatically reposition the pelvis. Hands, walls, slopes, moving platforms, friction and collisions are outside this model. Do not use the foot-only scan to judge a ledge hang or hand-supported vault.
- **Flight correction** changes translation. It does not generate anticipation, push-off forces, rotations, landing absorption or smooth velocity across the two boundaries. Inspect those transitions yourself. Travel is linear in horizontal world space.
- Use 3–601 inclusive frames and one local, editable, full-strength action on the supplied Zero Point hierarchy. The optional mannequin has another bone layout. Muted, driven, locked or modified location curves, active NLA tracks and unsupported export constraints can prevent baking. Check the error before trying again.
- The original action retains its curve data. The copy samples changed location channels at whole frames, including the source key span. Bézier tangents and subframe motion can change outside the jump. For a newly keyed channel, switching to an action without keys on that channel can retain its last value. Undo is the safest immediate revert. Both demo actions include neutral export helper keys.
- Live readings update when scrubbing. Scan and preview results are in memory. Refresh after pose edits. Reopening, Undo and Redo clear previews. If the input mass path changed, apply requests another preview.
