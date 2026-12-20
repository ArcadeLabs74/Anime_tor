# Motion Tools · Blender feature parity backlog

## 0.21.0 · Advanced Auto Pose

- [x] Solve six independent position targets with world capture, object goals, bend limits and a reversible action preview. [Guide](docs/MULTI_POSE.md)
- [x] Check five [live Cascadeur cases](evidence/POSE21.md), saved Blender frames and half frames, failed edits and preview discard.
- [ ] Match starting stance and mirror the step to isolate head and support-leg response. Compare more crouch depths before changing body follow.
- [ ] Check interactive undo and redo. Extend world pins across a frame range with contact and transition checks.

## 0.20.0 · Action blending

- [x] Match foot phase and align heading for compatible Zero Point actions. Check each library take as an incoming clip and both demos at half frames. [Guide](docs/BLENDING.md)
- [x] Run a [live Cascadeur copy comparison](evidence/BLENDING.md) using a transform ramp and the Blender walk-to-run root track.
- [ ] Measure equivalent full-body joins with fixed and moving pivots, rotation transfer and foot cleanup. Test more action pairs, non-level contacts, other frame rates and interactive undo.

## 0.19.0 · Motion Sequence

- [x] Assemble forward motions into an editable Zero Point action with root travel, heel alignment, toe clearance and timing controls. [Guide and checks](docs/SEQUENCE.md)
- [x] Capture a [Blender baseline](evidence/sequence-blender.csv) and [static reference evidence](evidence/SEQUENCE.md) for a controlled comparison.
- [ ] Measure a matching walk-to-run join in Cascadeur with fixed and moving pivots. Compare clean-up options, key timings, landing and stop. Keep interval paste and AI inbetweening parity open.
- [ ] Extend the fixed clip set to validated user actions with contact detection, leading-foot selection and turning. Test interactive undo, different frame rates and terrain.

## 0.18.0 · Coordinated motion

- [x] Coordinate pelvis, shoulders, elbow guides, hands and foot roll with support and flight.
- [x] Compare walk, run, jump and landing with three CMU takes from the side, front and rear. [Review](docs/RHYTHM.md)
- [ ] Improve knee timing, test against new takes of matching terrain and jump style, and check subframe contacts before accepting realism.

## 0.17.0 · Recorded motion

- [x] Review five flagged takes and separate changes to the motion from changes to the checks.
- [x] Add optional recorded reach and interval examples. [Results and tests](docs/RECORDED.md)
- [x] Compare solved walk, run, jump and landing sequences with capture from three angles. Measure sliding and heel contact before accepting realism.

The deliverable is one Blender extension. Keep editable actions, armatures, constraints, drivers and keyframes native wherever possible. Use REA during development only. Start with M1, then M2 and M3. M4–M6 depend on the rig and sampling work. File exchange and workspace work can proceed independently.

[Action checklist](ACTIONS.md) · [Full local inventory](coverage.csv) · [First reference test](README.md)

## M0 · Scope and evidence
- [x] Index 23 tool libraries, 104 Python command and script files and 2,974 UI identifiers across the shipped translation catalogs.
- [x] Verify REA and Ghidra on libtool_fix_foot.so and save the [static overview](evidence/fix-foot.json).
- [ ] Record the reference app version, enabled modules, rig type, units and frame rate for every comparison.
- [ ] Walk every menu, context menu, editor, property panel and shortcut in a running session. Add missing workflows and flag unavailable, duplicate or obsolete entries.
- [ ] Map each action to a Blender operator or a documented gap. Audit the settings, scene defaults and view options in coverage.csv separately.
- [ ] For each feature capture inputs, output transforms, key times, selection and error cases. Link findings to tests and record any divergence.

## M1 · Foot contact and safe editing
- [x] Package a 3D View sidebar and sample the evaluated active bone in world XY over a manual interval. Restore time after sampling.
- [x] Test moving armature, vertical movement, peak frame, subframe restoration and unregister in Blender 5.2.2.
- [x] Locate the processor in libtools.so and [trace direct calls](evidence/TRACE.md) with Craft Anything and objdump.
- [x] Add first-frame XY locking on an action copy with a numerical preview and rollback on missed targets.
- [x] Test the 24-frame rotating-parent fixture and a two-bone IK chain in Blender 5.2.2. Verify both actions after save and reopen.
- [ ] Trace FixFoot and FixFoot_KeepKeyFrames from UI action to transform updates. Compare both on the 24 fps fixture.
- [x] Map optional heel and toe markers per IK control. Scan by floor height, velocity and contact duration.
- [x] Add per-plant review, jump, exclusion, forced pivots, smooth transitions and optional location-key protection.
- [x] Validate both heel and toe patches in the [practice scene](Footwork.blend) with the packaged 0.3.0 code.
- [x] Compare pinned and corrected trajectories in the viewport and jump to the largest change.
- [ ] Color contact spans directly on the trajectory.
- [ ] Verify interactive preview, cancel, apply and single-step undo in the Blender UI.
- [ ] Handle leg reach limits and knee popping on a full character.
- [ ] Validate both feet, slopes, moving platforms and intentional slides.
- [x] Pass the flat Blender test under 1 mm drift with unchanged outside poses and repeat on a constrained IK chain (manual head lock).

## M2 · Animation editing
- [ ] Map tracks, folders, labels and object membership to action slots, channel groups and markers.
- [ ] Implement interval selection, insertion, removal, stretch, retime, playback, key navigation and iterative edits.
- [ ] Compare FK, IK, GR and fulcrum keys. Implement switching and baking without pose jumps.
- [ ] Match step, fixed, linear, Bézier, clamped and viscous curves, easing weights and custom tangents.
- [ ] Add offset cycles, inactive frames, loop resizing and seamless root displacement.
- [ ] Add pose and interval copy, relative paste, mirrored paste, symmetry planes and left/right pairing.
- [ ] Build Tween Machine, attractors, smoothing, noise, reverse, untwist, reduction and unbaking tests.
- [ ] Support additive layers, masks, weights, mute, solo and flatten. Compare with Blender NLA blending.
- [x] Capture object origin, active bone head, tail, paired endpoints and parent head. Draw crossbars, key markers and frame labels. See the [guide](docs/TRAJECTORIES.md).
- [x] Add previous and next key jumps, range selection and world translation edits on a duplicate action.
- [x] Verify snapshot comparisons and capture a [Blender viewport screenshot](docs/viewport.png).
- [ ] Add direct dragging, multiple fixed targets, pivot-relative paths, direction, rotation, axis locks, linked tangents and smoothing. Compare [reference behavior](evidence/TRAJECTORY.md).
- [x] Add ghost meshes, frame/key timing, past and future, opacity, display spacing and Zero Point control shortcuts. [Tests and usage](docs/ZERO_POINT.md)
- [ ] Add silhouette outlines, object tracking and camera-relative previews.

## M3 · Rigging and pose controls
- [x] Ship an original [full-body mannequin](Full-Body.blend), four IK chains, bend controls, fingers, a rig builder and full-pose keying. See [verification](docs/FULL_BODY.md).
- [ ] Add IK/FK switching, imported mesh fitting and full-body pose solving.
- [ ] Define reusable bone maps, rest transforms, axis conventions, scale checks and rig validation.
- [ ] Build rig setup mode, joint placement, template matching, automatic rig creation and custom limb chains.
- [ ] Add point and joint controls, extra parents, chain IK, pole targets, twist, stretch and joint limits.
- [ ] Add point, spherical, multi-transform and look-at constraints with space switching and baking.
- [ ] Build control picker, named selection sets, visibility and selectability filters, group exchange and shortcuts.
- [ ] Support bind, model and default poses, namespaces, batch rename, rig metadata and correction tools.
- [ ] Test a simple biped, Rigify, a custom rig and a nonhuman chain. Verify save and reload.

## M4 · Physics and contacts
- [x] Add 14 adjustable weighted segment samples, live mass and support overlays, a static margin and contact intervals for Zero Point. [Guide](docs/PHYSICS.md)
- [x] Estimate dynamic support and correct COG translation with four IK endpoints checked on Zero Point. [Guide and verification](docs/DYNAMICS.md)
- [x] Scan body capsules, floor and one box. Report overlap intervals and jump to peaks.
- [x] Preview and bake single-hand box clearance on a copy. Check the selected forearm and preserve other endpoints.
- [x] Fit a flat walk to steps and slopes, limit knee bend and pelvis height, lock short stance drift and verify wrist and ankle targets. [Terrain](docs/TERRAIN.md)
- [x] Scan a collection of mesh bounds and clear multiple boxes for one wrist in a single pass.
- [ ] Extend the static terrain support estimator to moving platforms and load-bearing hand contacts.
- [ ] Add fitted rigid shapes, simultaneous bilateral clearance and upper-body joint limits.
- [x] Fit ballistic arcs to takeoff and landing. Verify gravity, apex, duration, units and unequal endpoint heights. [Test results](docs/PHYSICS_ENGINE.md)
- [x] Apply flight translation on a duplicate action and verify the source pose and four hidden export helpers across 45 demo frames.
- [ ] Create box, capsule, convex, skin-derived and kinematic colliders. Edit shapes and visualize penetration.
- [ ] Implement collision cleanup with pinned controls, contact surfaces and joint limits. Test self and environment contact.
- [ ] Separate root, center-of-mass and relative limb motion. Test recomposition and compensation on a jump.
- [x] Prototype [Advanced Auto Physics](docs/ADVANCED.md) with multiple flights, flat-foot locks, weight transfer, adjustable momentum and compression, measured residuals and editable action preview.
- [x] Add [adaptive flight response](docs/RAMP.md), static mesh contact sampling, speed-sensitive foot anchors, spine counter-lean, live action comparison and sampled motion checks.
- [x] Add [walk and run correction](docs/LOCOMOTION.md), a next-footprint check, stride scaling, cadence estimation, moving IK poles, wrist alignment and continuous pose keys. Test frame 41 and the full walk and run.
- [ ] Compare step prediction with measured motion across rigs and frame rates. Handle turns, stops, variable cadence and toe roll.
- [ ] Add ragdoll and secondary motion previews. Compare pinned contacts and recovery over multiple frame rates.
- [ ] Implement cancellable previews, apply all frames or keys only, optional border keys and parameter presets.

## M5 · Assisted animation
- [x] Extract torso, shoulder and limb swivel labels across 21 clips with two held-out performers. Train with over 100,000 augmented examples.
- [x] Add [coordinated hand reach](docs/COORDINATED.md), pose similarity weighting, elbow and optional knee swivel, geometric retry, endpoint and sole tests.
- [ ] Improve knee swivel on fresh performers and compare against unchanged pole positions. Keep learned knee swivel off by default.
- [ ] Evaluate head and gaze, independent shoulder motion and wrist orientation. Collect animator ratings on unseen poses.
- [x] Transfer CMU BVH and compatible FBX limb targets, pelvis and spine to a Zero Point action copy. Check a BVH to FBX round trip.
- [x] Capture opt-in local corrections, generate planted synthetic reaches, filter pairs and mirror the training partition.
- [x] Train and export an expanded model, compare against two held-out performer clips and recheck Vault. [Training pipeline](docs/TRAINING.md)
- [ ] Add full joint orientation transfer, source contact detection, marker-based floor fitting and post-transfer foot locking.
- [ ] Add more unseen performers and review artist-approved reaches by movement type before changing defaults.
- [x] Prepare an optional hand-reach proposal interface with geometric fallback and five test poses. [Contract](docs/PROPOSALS.md)
- [x] Train a local Zero Point body-shift model, export ONNX, evaluate two inference backends and verify continuous hand drags, cancel, key and fallback. [Results](docs/LEARNED.md)
- [x] Compare geometric and learned modes on held-out Vault transitions. Keep geometry as default due to lower mean error.
- [ ] Collect diverse authored one-hand reaches with pinned feet. Reserve new clips for testing. Review animator ratings and continuity before promoting learned reach.
- [ ] Verify separate redistribution rights and skeleton compatibility before bundling any third-party checkpoint.
- [ ] Capture Auto Posing behavior with sparse hand, foot, pelvis and head targets. Test locks, pins and asymmetric poses.
- [x] Implement [Zero Point Auto Pose](docs/AUTO_POSE.md) for one hand, foot or COG with endpoint verification, drag preview, cancel and key on copy.
- [ ] Compare temporal continuity, add configurable pins and head targets, and test joint limits across extreme poses.
- [x] Fit learned cubic paths for the body, wrists and ankles on Zero Point. Preview and retain editable breakdown keys. Check endpoint poses, detected stance contacts, rollback and key protection. [Results](docs/INBETWEENS.md)
- [x] Compare linear, eased and learned paths on 12,859 held-out intervals.
- [ ] Extend the single-gap pass to multiple selected poses, moving roots, sloped contacts, collision-aware swings and reduced key density.
- [ ] Implement Auto Interpolation for intervals and keys. Compare timing, overshoot and contacts against ordinary curves.
- [ ] Benchmark inbetweening, style choices, motion generation and root references using independently available models or solvers.
- [ ] Evaluate mocap input, motion recording, cleanup and filters. Track model availability, supported inputs and compute costs.
- [ ] Test retargeting across proportions, rest poses, scale, root motion, facial tracks and contact preservation.

## M6 · Exchange and integrations
- [ ] Round-trip FBX, DAE, GLB, USD and BVH where supported. Test model, scene, selection, animation and range variants.
- [ ] Test quick export, re-export, FBX synchronization, in-place export, hierarchy, bone IDs and track metadata.
- [ ] Evaluate CASC, PartsCasc, SF3, DNA and legacy conversion separately with fixtures. Document unsupported fields.
- [ ] Map MetaHuman, DAZ, Auto-Rig Pro, Roblox, Unreal Live Link and Meshy workflows. Test optional bridges independently.
- [ ] Check weapon slots, object attachment, offset objects, custom export and studio-specific commands against available samples.
- [ ] Test video export, audio sync, image sequences, bound reference video and camera framing.

## M7 · Workspace and release
- [ ] Map scene tabs, workspaces, startup, versioned saves, recovery, asset handling and scene merging onto Blender.
- [ ] Cover manipulators, pivots, snapping, primitives, rulers, lights, cameras, grids, silhouettes and viewport overlays.
- [ ] Map composition, environment, materials, exposure, render options and visualization preferences.
- [ ] Cover outliner, property and node editing, hotkeys, presets, event log, scripting console, reload and optional automation.
- [ ] Classify application-only items such as account, licensing and help separately from animation features.
- [ ] Test registration, upgrade, disable, undo, linked data, multi-rig scenes, long takes and recovery from interrupted solves.
- [ ] Publish compatibility matrix, performance measurements, example files, operator guide and reproducible extension ZIP.

## Completion rule
Check a feature only after a reproducible Blender test and a reference comparison, or a documented native Blender equivalent. Record blocked features and intentional differences explicitly. A matching label alone is insufficient.
