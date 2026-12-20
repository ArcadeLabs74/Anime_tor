# Motion Tools · implementation and verification

## 0.21.0 · Advanced Auto Pose

[Guide and reproduction](MULTI_POSE.md) · [Measured results](pose21-results.json) · [Live Cascadeur comparison](../evidence/POSE21.md)

## 0.20.0 · Motion Blend

[Guide and reproduction](BLENDING.md) · [Measured results](blend-results.json) · [Live Cascadeur test](../evidence/BLENDING.md)

## 0.19.0 · Motion Sequence

[Guide and reproduction](SEQUENCE.md) · [Measured results](sequence-results.json) · [REA comparison plan](../evidence/SEQUENCE.md)

## 0.18.0 · Coordinated motion

[Guide, tests and reproduction](RHYTHM.md) · [Measured results](rhythm-results.json)

## 0.17.0 · Recorded motion

[Implementation, verification and limitations](RECORDED.md) · [Step comparison](recorded-comparison.mp4) · [Retarget review](../motion-library/review.png)

[User guide](TRAJECTORIES.md) · [Backlog](../TASKS.md) · [Action review](../ACTIONS.md)

Version 0.15.0 adds [Locomotion](LOCOMOTION.md), moving IK poles, posture and arm swing, timing estimates, stride adjustment and continuous pose keys.

Version 0.14.0 adds [terrain fitting and adaptive landing response](RAMP.md), spine compensation, playback comparison and sampled motion scoring.

Version 0.13.0 adds [Advanced Auto Physics](ADVANCED.md) for repeated flat-ground jumps, weight transfer, planted feet and landing response. The guide includes reproduction commands and the measured balance tradeoff.

Version 0.12.0 adds [two-pose interpolation](INBETWEENS.md), editable previews, held-out interval benchmarks and a step comparison.

## Release history

Version 0.11.2 adds [coordinated reach](COORDINATED.md), its 13-output training scripts and a four-way action comparison.

Version 0.11.1 adds [the training pipeline](TRAINING.md), a second optional model, local approval and partial Zero Point motion transfer.

Version 0.11.0 adds [experimental learned hand reach](LEARNED.md), CPU inference, an editable comparison demo and a held-out Vault benchmark.

Version 0.10.0 adds [terrain fitting and collection obstacles](TERRAIN.md) and the [optional reach provider interface](PROPOSALS.md).

Version 0.9.0 adds [dynamic balance, collision review and hand clearance](DYNAMICS.md) via `motion_tools.dynamics`. The guide includes the release tests, REA records and scene rebuild steps.

| Version | Delivered behavior |
|---|---|
| 0.1.0 | Measure peak horizontal displacement from the first planted frame |
| 0.2.0 | Bake a manual XY lock on an action copy, verify evaluated results and restore time |
| 0.3.0 | Detect heel and toe intervals, review or exclude plants, blend corrections and protect keyed poses |
| 0.4.0 | Sample, draw and compare trajectories. Navigate local keys and offset a pose in world space on an action copy |
| 0.5.0 | Full-body mannequin builder, hand and foot IK, finger joints and full-pose keying |

Version 0.6.0 adds [ghost poses and Zero Point control shortcuts](ZERO_POINT.md) via motion_tools.ghosts and motion_tools.select_control.

See the [full-body guide](FULL_BODY.md) for rig architecture, limitations, and 0.5.0 verification.

Version 0.7.0 adds [Zero Point Auto Pose](AUTO_POSE.md) via motion_tools.auto_pose.

Version 0.8.0 adds [Auto Physics](PHYSICS.md) via motion_tools.physics and motion_tools.support_frame. See [equations, constraints and tests](PHYSICS_ENGINE.md) and the [source](../motion_tools/physics.py).

## Runtime architecture

Blender 5.2.2 LTS on Linux was used for the release. The manifest declares Blender 5.2.0 minimum and GPL-3.0-or-later. The extension uses Blender's bundled Python, bpy, mathutils, gpu, gpu_extras and blf. Cascadeur, Craft Anything and REA are used only during research.

| Source | Operators and responsibilities |
|---|---|
| [Registration and panel](../motion_tools/__init__.py) | motion_tools.drift, sidebar controls, registration order and property cleanup |
| [Lock](../motion_tools/lock.py) | motion_tools.lock, shared validation, sampling, world-to-local conversion, baking, error checks and rollback |
| [Contacts](../motion_tools/contacts.py) | motion_tools.scan, apply_contacts, page and jump. Per-bone configuration, pivot classification, review and correction planning |
| [Trajectory](../motion_tools/trajectory.py) | motion_tools.path and path_offset. Scene settings, snapshots, overlay, key navigation, comparison and translation editing |

### Foot contacts

The scanner uses evaluated marker positions and effective frame rate. A candidate must be near the floor and slow enough on at least one neighboring interval. The previous pivot wins while valid. Otherwise the closest qualifying point wins. Consecutive equal labels become spans after minimum-duration filtering. A forced interval bypasses these thresholds.

The planner holds one pivot's XY at a time. It carries the prior correction through a direct handoff. Cubic smoothstep weights taper the release and ease the approach, with the approach delta bounded by floor tolerance. Protection fades corrections near non-generated location keys. The lock converts each world target to local space and checks control and marker tracking to 0.00001 BU. Validation failure during application restores the original action and removes the failed copy.

### Trajectories

The cache uses scene session IDs. A snapshot stores object session ID, bone name, track mode, range, world vectors, action name, local transform key times and travel. Capture is linear in frames plus the scanned action keys. The clock is restored in a finally block. A frozen reference shares the original snapshot until the next capture. Peak search compares matching tracks over the range intersection, with the first maximum winning ties.

A POST_VIEW handler draws polylines, points and pairs. POST_PIXEL projects text and suppresses nearby labels. Neither callback advances time or writes animation. Drawing is linear in visible track samples and batches are reconstructed on redraw. Long ranges can affect responsiveness. The limit is 10,001 sampled frames. Persistent load, undo and redo callbacks clear cached data. Unregister removes callbacks, draw handlers and extension properties.

Pose editing reads the evaluated world matrix, applies the requested translation, converts to local space, chooses the matching action slot on a duplicate and keys location. It verifies the resulting world head within 0.00001 BU, rolls back a missed target and refreshes after success. Existing locks, connected bones, constraints, active NLA, location drivers, nonconstant extrapolation and unsupported curves are rejected by shared validation. Each copy is independent.

### Operator examples

Run in Blender's Python console after enabling the extension and selecting Foot IK in the practice scene.

```python
import bpy
cfg = bpy.context.scene.motion_path_settings
cfg.part = 'BOTH'
bpy.ops.motion_tools.path(command='BUILD')
bpy.ops.motion_tools.path(command='PIN')
bpy.context.scene.frame_set(30)
bpy.ops.motion_tools.path_offset(delta=(0, 0, 0.05))
bpy.ops.motion_tools.path(command='PEAK')
```

The other path commands are PREV, NEXT, DROP and CLEAR. Track values are HEAD, TAIL, BOTH and PARENT. Object Mode automatically captures ORIGIN.

## Reproduce the build and checks

From the project root in Bash, with Blender on PATH and the practice scene present, use a clean output folder or move an earlier build aside.

```bash
set -e
blender -b --factory-startup --command extension build --source-dir motion_tools --output-dir .
blender -b --factory-startup --command extension validate motion_tools-0.21.0.zip
for test in smoke contact ik plants trajectory package full_package
do
    blender -b --factory-startup --python-exit-code 1 -P "tests/$test.py"
done
```

### 0.4.0 verification record · 17 December 2026

| Check | Observed result |
|---|---|
| Manifest and ZIP | Blender parsed the manifest. Package contained four Python files and the manifest |
| [Smoke](../tests/smoke.py) | Passed. Initial peak 0.04 BU at frame 12, locked result under 0.000001 BU |
| [Contact](../tests/contact.py) | Passed. Rotating parent, outside frames and source action. Max matrix element error 5.96e-8 |
| [IK](../tests/ik.py) | Passed. Peak endpoint error 2.53e-7 BU, save and reopen retained both actions |
| [Plants](../tests/plants.py) | Passed. Heel and toe roll, blended release, protected keys, exclusions and forced toe |
| [Trajectory](../tests/trajectory.py) | Passed. Object origin travel, frame restoration, key wrap, disjoint ranges, parent, both endpoints, offset on a scaled rig with a rotating parent, clear, load and unregister |
| [Packaged extension](../tests/package.py) | Passed. Imported extracted ZIP contents, opened the practice file, compared snapshots and verified both patches. Peak 0.2000000443 BU at frame 24 on HEAD |
| [Viewport](../tests/viewport.py) | Separate Blender process rendered the overlay and sidebar. [Screenshot](viewport.png) inspected. Window closed after capture |

The viewport script is a dedicated GUI fixture. Run it only in a new Blender process because it quits that process and replaces the documentation screenshot.

```bash
blender --factory-startup -p 50 50 1300 880 "$PWD/Footwork.blend" -P "$PWD/tests/viewport.py"
```

[Demo builder](../tests/demo.py) regenerates Footwork.blend and overwrites the practice file. The packaged test uses the existing file. It does not install the add-on into saved preferences. Interactive undo, dialog cancellation, large production rigs, other operating systems and exact Cascadeur parity remain unverified. Test deployment on a copy of production animation.
