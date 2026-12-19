# Auto Pose · Zero Point · 0.7.0

[Extension ZIP](../motion_tools-0.19.0.zip) · [Reach demo](../Zero-Point-Auto-Pose.blend) · [Solver](../motion_tools/posing.py)

![Zero Point left hand reaching with the Auto Pose controls open](auto-pose.png)

## Pose with one control

1. Install the extension ZIP through Blender Preferences → Add-ons → menu → Install from Disk. Enable Motion Tools. Restart Blender if replacing a previous release.
2. Open the Reach demo and press Space to play. The original Vault start pose becomes a 25-frame reach and return. Frame 13 holds the left-hand reach. The original actions remain in the file. No embedded scripts are needed.
3. Stop playback at a whole frame. In the 3D View press N → Motion Tools → **Auto Pose**. Pick a hand, foot or Body center. Choose **Drag to Pose** and move the pointer a short distance. You do not need to hold down the button. X, Y or Z constrains movement to the selected world axis. Press the same key to free it. For a direction pointing directly into the screen, orbit first or use numerical input.
4. Left-click or press Enter to key the result on a duplicate action. Escape or right-click restores the preview. An unreachable target displays a warning. Move closer or cancel.
5. Alternatively, use **Enter Offset**. At frame 13 try X 0.02, Y 0.01 and Z 0.03 in the demo's Blender units. The offset is relative to the visible joint at the beginning of the operation.
6. Scrub the edit. Blender interpolates adjacent frames, so check contacts on both sides. Use Undo immediately or return to the original action in the Action Editor. Each confirmation creates an independent action. Recapture ghosts and refresh trajectories after an edit.

## What follows the target

- **Hand** moves one wrist. Body follow distributes some of the move to the COG. Spine lean rotates the lower spine toward the target. The other wrist and both ankles stay pinned.
- **Foot** moves one ankle. The COG follows within reach of the other ankle and both wrists.
- **Body center** moves CTRL_COG with both wrists and ankles pinned. If the request would pull a limb loose, use a smaller offset.
- **Body follow** defaults to 0.35. It is a preference. The solver may move the body farther to maintain reach. **Spine lean** defaults to 0.65. Set it to zero to disable the extra rotation on hand moves.

Pins hold the visible wrist and ankle positions at the edited frame. If the original IK control sits beyond its limb's reach, the tool aligns it to the visible joint on the duplicate. This can add keys to other IK controls. No ground detection, collision test, automatic balance, finger grasp, head target or timing correction is performed.

## Rig requirements

Use the supplied Zero Point hierarchy in Pose Mode. The panel also offers control selection from Object Mode. Set both arms and legs to full IK and disable both weapon-follow sliders. Use a local full-strength Replace action with one layer and strip. Disable active NLA tracks and use editable location curves, unlocked COG and target locations, and the original quaternion spine control. The supplied mannequin uses a different hierarchy. This solver does not retarget other rigs.

## Implementation

The operator is `bpy.ops.motion_tools.auto_pose(delta=(0.02, 0.01, 0.03))` with a selected IK control or CTRL_COG. The current options are stored in `scene.mt_pose.follow` and `scene.mt_pose.lean`.

[The solver](../motion_tools/posing.py) records the starting pose, transforms the world offset into armature space and computes a preferred COG translation. For a hand it limits the spine rotation to 24 degrees. It projects body translation onto four reach spheres for up to 40 iterations, then evaluates the actual IK chains in Blender. It rejects solutions outside the reach tolerance, with body translation above 0.45 rig units, or with a wrist/ankle miss above 0.0005 rig units. It restores on cancellation and verifies again after keying the action copy. Use short moves and inspect the result for elbow or knee flips. The spine influences the head through the existing bone hierarchy.

## Validation on Blender 5.2.2

- [Pose tests](../tests/posing.py) covered all five targets on Vault frame 6, preview restoration, pin error, frame changes, action isolation and rejection of a four-unit reach.
- [Clip matrix](../tests/reach_matrix.py) passed 60 previews. Four targets were tested at the start, midpoint and end of Vault, Ledge_Climb, Ledge_Hang, Ledge_Grab and Mantle with a world offset of (0.025, −0.03, 0.04). Larger moves can still be infeasible.
- [Demo generator](../tests/reach_demo.py) creates Reach from Vault frame 1 and saves a separate file. [Archive test](../tests/pose_package.py) verified the saved wrist displacement of (0.24, −0.23, 0.57) at frame 13, both foot pins, another keyed edit and trajectory capture.
- [Viewport test](../tests/pose_view.py) used simulated input in a dedicated Blender window to preview a drag, cancel it, and confirm a second drag. The numerical dialog, axis shortcuts and manual Undo still need interactive coverage.

Run from the project root after building the ZIP. These three tests do not write to the input blend files.

```bash
blender -b --factory-startup -Y Zero-Point-Review.blend --python-exit-code 1 -P tests/posing.py
blender -b --factory-startup -Y Zero-Point-Review.blend --python-exit-code 1 -P tests/reach_matrix.py
blender -b --factory-startup -Y Zero-Point-Auto-Pose.blend --python-exit-code 1 -P tests/pose_package.py
```

## Reference boundary

[REA evidence](../evidence/auto-posing-rea.json) ev_72b3a6fe8d73a8d6e25a8749950f55c1ccc9584fd4f4ca1ac11ed3fbc2021700 identifies the installed libtool_auto_posing.so through Ghidra 12.1.2. The bundled Python interface exposes lock and update operations. The static overview does not establish the reference solver, learned model, pin behavior or accuracy. Motion Tools uses an independent geometric solver. No exact Cascadeur equivalence has been verified.
