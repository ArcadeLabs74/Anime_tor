# Auto Physics · implementation and test record

[Animator guide](PHYSICS.md) · [Solver](../motion_tools/physics.py) · [Shared curve code](../motion_tools/lock.py) · [Static investigation](../evidence/PHYSICS.md)

## Scope and data flow

The extension runs locally inside Blender. REA and Ghidra are research tools only. The Auto Physics panel recognizes the Zero Point armature by named controls and deform bones. All sampling uses evaluated pose transforms in world space. Scan records the previous frame and subframe and restores them in a finally block. The GPU callback draws through geometry in POST_VIEW without creating objects or changing time.

The scene property group is `scene.mt_physics`. Its settings are saved in the file. The cache has one entry per scene, keyed by the rig, active action, time range, weights, ground settings, gravity, frame rate and scale. A second scan replaces the first. Same-action edits can leave the drawing stale. Apply samples again and checks the old center path against the new one to 0.00001 BU. Load, undo, redo and unregister release the cache. Disable removes the draw handler and scene properties.

## Mass model

For segment samples p and relative weights w, the estimate is **C = Σ(w p) / Σw**. The defaults sum to 100 after counting paired parts twice. They are design choices for this rig. Each sample is a point with no inertia tensor.

| Segment | Default per instance | Position |
|---|---:|---|
| Trunk | 50 | 52% from pelvis head to spine_03 tail |
| Head and neck | 8 | 55% from neck_01 head to head tail |
| Upper arm | 3 | Upper arm midpoint |
| Forearm | 2 | Lower arm midpoint |
| Hand | 1 | Hand midpoint |
| Thigh | 10 | Thigh midpoint |
| Shin | 4 | Calf midpoint |
| Foot | 1 | Midpoint between foot head and ball tail |

## Support geometry

Zero Point stands on rest-plane Z = 0 with the feet facing negative Y. The ankle and toe bone heads are above the sole. Six points per foot approximate contact, two lateral edges each at the heel, forefoot and toe. Y offsets measured toward the front from the foot head are −0.045 and +0.105. The toe pair uses +0.074 from the ball head. For each sample use world matrix × posed bone matrix × inverse rest bone matrix × rest point. This captures toe flexion separately.

Accept points within the floor band, project to XY, remove duplicates and compute a monotone chain convex hull. An edge cross-product test determines inside or outside. The margin is the signed minimum distance to the finite edge segments, including corner distances. Fewer than three noncollinear points have no area. Below-floor detection takes precedence. Consecutive states are grouped regardless of which side contributed. The scan uses height alone, so it can include a sliding foot.

## Flight model

Let A and B be the sampled centers at frames a and b. Let T = (b − a) × fps_base / fps, u = (f − a) / (b − a), and g be positive downward acceleration in BU/s².

```text
Ctarget(u) = (1 − u) A + u B + (0, 0, 0.5 g T² u (1 − u))
u_peak = clamp(0.5 + (B.z − A.z) / (g T²), 0, 1)
peak_frame = a + u_peak (b − a)
```

The path interpolates both endpoints, permits different heights, and has constant downward acceleration. The continuous apex can lie between integer samples. The maximum displayed shift is the largest sampled Euclidean distance. Manual gravity is divided by scene scale_length. The tool rejects nonvertical or disabled scene gravity when Scene gravity is selected.

For each interior frame, convert the world difference to a local root location delta using the inverse of the armature world basis times the root rest basis. Keep both endpoint locations and one guard on each side. Shared baking preserves integer samples outside the interval, skips unchanged channels and assigns linear interpolation on changed curves.

### Export helper issue found during testing

The first implementation matched the mass path but a full pose-matrix comparison exposed errors up to 0.23022 on four hidden export bones. Their Child Of targets and their parents both translated. The final implementation subtracts the parent contribution in the local basis of ik_hand_l, ik_hand_r, ik_foot_l and ik_foot_r. It first checks for the expected single full-strength Child Of targeting the matching hand or foot on the same armature. These non-deforming helpers are the only exception to the shared free-control constraint check.

Apply duplicates the action, keeps the matching slot, then checks every evaluated bone head against the source plus the planned shift within 0.0005 BU, including the guard frames. It checks the estimated center to 0.0001 BU within flight. On failure it switches back, restores helper values, removes the failed duplicate and restores the playhead. Successful application gives the original a fake user. No external export was performed.

## Verification · Blender 5.2.2 LTS on Linux

| Check | Observed result |
|---|---|
| Practice animation | 45 frames, 30 fps. Flight 13–31, duration 0.600 s |
| Draft | Peak at 21.8582, world Z 1.5098 BU, largest sampled correction 0.243891 BU |
| Contact scan | Inside support 1–13 and 31–45, no contact 14–30 |
| Reopened corrected action | Largest center deviation 3.77 × 10⁻⁷ BU |
| All 79 bone transforms, 45 frames | Largest matrix element difference from expected translated pose 1.30 × 10⁻⁶, including outside poses |
| Geometry and conditions | Inside, outside, degenerate hull, below floor, altered weights and invalid gravity passed |
| Timing and scale | Unequal endpoint heights, exact endpoints, analytical apex, 24, 30/1.001 and 60 fps, 0.01 manual scale passed |
| Failure path | Injected mass verification error restored the source and removed the failed copy |
| Regression | Motion paths, Zero Point ghosts, full-body creation, foot plants, Auto Pose and packaged Reach tests passed |
| Viewport | Inspected [jump](jump.png) and [support](support.png) screenshots. Export helper correction was added afterward and tested against the complete pose matrices |

### Reproduce

Run from the project directory after building the extension. Embedded scripts are disabled with -Y. The package test extracts the ZIP into a temporary directory and edits only in memory.

```bash
blender -b --factory-startup --command extension validate motion_tools-0.21.0.zip
blender -b --factory-startup -Y Zero-Point-Jump.blend --python-exit-code 1 -P tests/physics_package.py
```

[Package test](../tests/physics_package.py) includes a deliberate failure to verify rollback. [Demo generator](../tests/jump_demo.py) takes Zero-Point-Review.blend and overwrites Zero-Point-Jump.blend. [Viewport fixture](../tests/physics_view.py) replaces the two screenshots and quits its dedicated process. Run these only to regenerate the corresponding assets.

```bash
blender -b --factory-startup -Y Zero-Point-Review.blend --python-exit-code 1 -P tests/jump_demo.py
blender --factory-startup -Y -p 50 50 1400 940 "$PWD/Zero-Point-Jump.blend" -P "$PWD/tests/physics_view.py"
```

Example for a selected Zero Point rig with the draft action active in Blender's Python console.

```python
import bpy
cfg = bpy.context.scene.mt_physics
cfg.start, cfg.end = 13, 31
bpy.ops.motion_tools.physics(mode='ARC')
# Review the interval before applying.
bpy.ops.motion_tools.physics(mode='APPLY')
```

The other modes are SCAN, CLEAR, RANGE, START, END, BACK and MORE. The support_frame operator takes an integer frame. UI undo, nonstandard rig variants, subframe matching, dynamic balance and reference application parity remain unverified.
