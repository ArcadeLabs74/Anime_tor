# Zero Point · Ghost poses in Motion Tools 0.6.0

[Installable extension](../motion_tools-0.18.0.zip) · [Review file](../Zero-Point-Review.blend) · [Source](../motion_tools/ghost.py)

![Past, present and future in the Vault action](zero-point.png)

## See the vault

1. In Blender 5.2 use Preferences → Add-ons → menu → Install from Disk and choose the extension ZIP. Enable Motion Tools before opening the review file. The file's embedded Python scripts are unnecessary for this workflow.
2. Open Zero-Point-Review.blend. This copy uses your existing 79-bone Armature, Alpha_Joints and Alpha_Surface. It opens in Pose Mode at frame 6 of Vault with CTRL_COG selected and playback restricted to 1–21.
3. In the 3D View press N → Motion Tools → Ghost Poses → Capture Ghosts. Close the sidebar with N for more room. Scrub the timeline. The current rig remains editable. Cyan shows the past and orange the future.
4. The illustration uses a four-frame gap and visual spacing of 1.06, displaying frames 2 and 10 beside frame 6. Set **Visual spacing to 0** for true world positions before judging contact or distance. Spacing never moves the character.
5. In Full Body, choose COG, Pelvis, Head, a hand, a foot, elbow or knee pole, or Weapon. Enable hidden bone collections first. Use the existing IK and weapon-follow properties to suit your shot. Changing these sliders affects the rig. They do not automatically match IK and FK poses. Key changes deliberately.

## Review options

**Frame spacing** uses the playhead plus or minus multiples of Frame gap. **Action keys** uses the nearest integer keys anywhere in the active action. These five clips have keys every frame, so spacing is often more useful. **Two frames** pins A and B inside the cache, excluding the current frame. Past and Future toggles and Per side (1–3) apply to moving modes. Adjust opacity and Through body for visibility. Use Clear to release the cache.

Capture again after editing poses, switching actions, changing mesh visibility or changing the range. Only the settings are saved. Reloading, undoing or redoing clears the samples. Enable viewport overlays and keep the armature or a bound mesh active. Set the timeline or preview range to the action's length when switching clips. Ghosts appear only in the viewport.

## Implementation and limits

The operator samples evaluated visible meshes in world space, caches triangle indices and positions, restores the playhead and draws GPU batches only for the displayed frames. No scene objects or keyframes are added. The bounds are 2–250 frames, 2.2 million cumulative vertices and 4.5 million cumulative triangles. Shorten the preview range for complex scenes. Transparent surfaces may overlap. This release does not include silhouette outlines, automatic physics correction or IK/FK snapping. The existing trajectory editor still rejects constrained targets, including this rig's Child Of hand controls. Ghost capture works with those controls.

## Verification and evidence

- [Five-action test](../tests/zero.py) passed on Ledge_Climb (28 frames), Ledge_Grab (16), Ledge_Hang (61), Mantle (25) and Vault (21). It sampled both meshes, restored the frame and subframe and checked that scene object count stayed fixed. This script overwrites the review copy if rerun. The original file SHA-256 remained 2321cdf43576085a303791d6290328e75559e5cb37457aed9a2ad02abbd821c3.
- [Packaged test](../tests/zero_package.py) reopened the review copy, verified saved spacing, selected the left foot, right hand and COG, and checked frames 2 and 10. [Viewport test](../tests/zero_view.py) captures a screenshot and quits a separate Blender process. All rig files were opened with Blender's -Y option.
- [REA evidence](../evidence/ghost-rea.json) ev_b389951e311e5fda4d3e4ba5d37ca51080ed322f654b945e2c283380fd937b55 records Ghidra 12.1.2 inspecting libtool_ghost.so. The local action catalog lists seven GhostTool commands. The static library overview does not establish Cascadeur's rendering algorithm or timing rules. This Blender implementation uses independent sampling and drawing.
