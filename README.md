# Motion Tools for Blender 5.2

## Motion Tools 0.21.0 · Advanced Auto Pose

[Watch five poses](docs/multi-pose.mp4) · [Open the demo](Zero-Point-Multi-Pose.blend) · [Install the extension](motion_tools-0.21.0.zip)

Press Space to play, then stop at frame 1. With Zero Point selected, open **N → Motion Tools → Advanced Auto Pose → Step + reach → Preview pose on copy**. Set independent targets for both hands, both feet, body and head. Keep or discard the result.

[Controls and checks](docs/MULTI_POSE.md) · [Five live Cascadeur comparisons](evidence/POSE21.md)

## Motion Tools 0.20.0 · Motion Blend

[Watch both takes](docs/blend.mp4) · [Open the demo](Zero-Point-Blend.blend) · [Install the extension](motion_tools-0.21.0.zip)

Press Space to play the recorded walk, run and sudden stop. To try the left turn select Zero Point and open **N → Motion Tools → Motion Blend → Load Walk → Left turn → Stop**, then choose **Blend on New Action**. Combine two to eight compatible Zero Point actions, trim them and adjust overlap, easing, support foot and direction.

[Controls and results](docs/BLENDING.md) · [Live Cascadeur comparison](evidence/BLENDING.md)

## Motion Tools 0.19.0 · Motion Sequence

[Play the preview](docs/sequence.mp4) · [Open the Blender demo](Zero-Point-Sequence.blend) · [Install Motion Tools](motion_tools-0.21.0.zip)

Walk → Run → Jump → Land → Stop in one editable action. Press Space in the demo. To change the order, select Zero Point and open **N → Motion Tools → Motion Sequence**. Choose up to eight motions and click **Build Sequence on New Action**. Jump includes landing. Use the original rig at 30 fps on level ground.

[Controls and results](docs/SEQUENCE.md) · [Cascadeur reference investigation](evidence/SEQUENCE.md)

## Motion Tools 0.18.0 · Coordinated motion

Install [Motion Tools](motion_tools-0.21.0.zip) from disk in Blender 5.2. Open a scene, select the Zero Point rig and press Space. The results are editable actions. For a new pass use **N → Motion Tools → Natural Motion → Coordinate full body** on the original action.

| Demo | Three-angle comparison |
|---|---|
| [Walk on steps](Zero-Point-Rhythm-Walk.blend) | [Walk video](docs/rhythm-walk.mp4) |
| [Run](Zero-Point-Rhythm-Run.blend) | [Run video](docs/rhythm-run.mp4) |
| [Jump and landing](Zero-Point-Rhythm-Jump.blend) | [Jump video](docs/rhythm-jump.mp4) |

[Controls, measurements and remaining issues](docs/RHYTHM.md) · [Motion capture credits](motion-library/README.md)

## Motion Tools 0.17.0 · Recorded motion

[Install the extension](motion_tools-0.21.0.zip) and open the [step demo](Zero-Point-Recorded.blend). Press Space to play. In the [updated motion library](Zero-Point-CMU-Library-017.blend), select the armature and use **N → Motion Tools → Motion Library** to switch takes. [Compare the step](docs/recorded-comparison.mp4) · [Try Auto Pose and inbetweens](docs/RECORDED.md)

[Implementation tasks](TASKS.md) · [655 action checks](ACTIONS.md) · [Inventory](coverage.csv)

## Motion Tools 0.16.1 · CMU motion library

[Install the extension](motion_tools-0.21.0.zip) and open [Zero Point CMU Library](Zero-Point-CMU-Library.blend). With the armature selected choose **N → Motion Tools → Motion Library**. [Preview walk and run](motion-library/preview.mp4) · [Guide and limitations](motion-library/README.md)

## Motion Tools 0.15.0 · Locomotion

Open the [corrected step walk](Zero-Point-Locomotion.blend) or [flat run](Zero-Point-Run.blend) and press Space. The walk opens on **Walk | Locomotion**. The previous **Walk | Grounded** action is retained for comparison and has backward knees.

[Installable extension](motion_tools-0.21.0.zip) · [Walk comparison](docs/gait-comparison.mp4) · [Locomotion and continuous posing guide](docs/LOCOMOTION.md)

![Frame 41 before and after the posture fix](docs/frame-41.png)

## Motion Tools 0.14.0 · Terrain and landing response

[Install the extension](motion_tools-0.21.0.zip) with **Preferences → Add-ons → Install from Disk**. Open [Zero Point Ramp](Zero-Point-Ramp.blend) and press Space. To try it yourself, select **Double jump | Draft** in the Action Editor and choose **N → Motion Tools → Advanced Auto Physics → Preview Range Correction**. Use **Show Draft** and **Show Correction** while playing.

[Watch the ramp comparison](docs/ramp-comparison.mp4) · [Guide, checks and limitations](docs/RAMP.md)

![Two jump paths on an incline](docs/ramp-preview.png)

## Motion Tools 0.13.0 · Advanced Auto Physics

[Install the extension](motion_tools-0.21.0.zip) through Preferences → Add-ons → Install from Disk. Open [Zero Point Auto Physics](Zero-Point-Auto-Physics.blend) and press Space to watch two corrected jumps. Choose **Double jump | Draft** in the Action Editor to try **N → Motion Tools → Advanced Auto Physics → Preview Range Correction**.

[Watch the jump comparison](docs/jump-comparison.mp4) · [Illustrated guide and test results](docs/ADVANCED.md)

![Double jump with both trajectories](docs/advanced-preview.png)

## Motion Tools 0.12.0 · Inbetween Poses

[Install the extension](motion_tools-0.21.0.zip) via Preferences → Add-ons → Install from Disk. Open [Zero Point Inbetweens](Zero-Point-Inbetweens.blend) and play the step. To generate your own version choose **Step | Two keys** in the Action Editor, then **N → Motion Tools → Inbetween Poses → Preview Inbetweens**.

[Watch the three-way comparison](docs/step-comparison.mp4) · [Controls, tests and limitations](docs/INBETWEENS.md)

![Editable step preview](docs/between-preview.png)

## Motion Tools 0.11.2 · Coordinated hand reach

Install [Motion Tools](motion_tools-0.21.0.zip) via Preferences → Add-ons → Install from Disk. Open [Zero Point Coordinated](Zero-Point-Coordinated.blend). Pause at frame 13 and switch between **Compare | Geometry** and **Compare | Coordinated** in the Action Editor. Watch the shoulders and hips as the wrist holds its target.

[Illustrated guide and measured limits](docs/COORDINATED.md) · [Evaluation](evidence/body-comparison.json) · [Clip inventory](evidence/body-sources.json)

![Coordinated hand drag](docs/coordinated.png)

## Motion Tools 0.11.1 · Local training and motion transfer

Install [the extension](motion_tools-0.21.0.zip) via Preferences → Add-ons → Install from Disk. Open [Zero Point Training](Zero-Point-Training.blend) and compare the three hand reaches at frame 13. In the 3D View press **N → Motion Tools**. Auto Pose selects the model and Training Data transfers an animated rig or records one approved edit.

[Training guide and results](docs/TRAINING.md) · [Model metrics](evidence/training-metrics.json) · [Data provenance](evidence/training-sources.json)

![Expanded CMU drag](docs/training.png)

## Motion Tools 0.11.0 · Experimental learned hand reach

Install [Motion Tools](motion_tools-0.21.0.zip) from Preferences → Add-ons → Install from Disk. Open [Zero Point Learned](Zero-Point-Learned.blend). Switch between **Compare | Geometry** and **Compare | Learned** at frame 13. Both use the same wrist target.

[Controls, model and held-out comparison](docs/LEARNED.md) · [Provider interface](docs/PROPOSALS.md)

Geometry remains the default in new scenes. The demo turns learned reach on for comparison.

## Motion Tools 0.10.0 · Ground-aware walking

Install [Motion Tools](motion_tools-0.21.0.zip) through Preferences → Add-ons → Install from Disk. The [original terrain test](Zero-Point-Terrain.blend) exercises foot placement alone. Use [Locomotion](Zero-Point-Locomotion.blend) for the corrected full-body walk. To try the correction, select **Walk | Flat** in the Action Editor and open **N → Motion Tools → Terrain and Foot Placement**.

[Walkthrough, tests and limits](docs/TERRAIN.md) · [Pose provider interface](docs/PROPOSALS.md)

![Zero Point on steps and an incline](docs/terrain.png)

## Motion Tools 0.9.0 · Balance and collisions

Install [the Blender extension](motion_tools-0.21.0.zip) using Preferences → Add-ons → Install from Disk. Open [Zero Point Balance](Zero-Point-Balance.blend) and press N in the 3D View. In **Motion Tools → Balance and Collisions**, choose **Clear left hand** and click **Preview Hand Clearance**. At frame 23, compare the wrist paths, then apply on a copy to play the result.

[Illustrated walkthrough, measurements and REA evidence](docs/DYNAMICS.md)

![Hand clearance on Zero Point](docs/clearance.png)

## Motion Tools 0.8.0 · Auto Physics

[Install the extension ZIP](motion_tools-0.21.0.zip) and open [Zero-Point-Jump.blend](Zero-Point-Jump.blend). Press Space to see the corrected jump. For the comparison, switch to **Jump | Draft**, then open **N → Motion Tools → Auto Physics** and preview frames **13–31**. Use **Scan Support** for the full clip.

[Illustrated controls](docs/PHYSICS.md) · [Calculations and tests](docs/PHYSICS_ENGINE.md) · [REA findings](evidence/PHYSICS.md)

![Draft mass path and target flight](docs/jump.png)

## Zero Point · Auto Pose

[Install the extension](motion_tools-0.21.0.zip) and open [the animated Zero Point reach](Zero-Point-Auto-Pose.blend). Press N in the 3D View → Motion Tools → Auto Pose. Choose a hand or foot, click Drag to Pose, then move the pointer. Click to key an action copy or press Escape to cancel. [Guide, requirements and tests](docs/AUTO_POSE.md).

## Zero Point · Ghost poses

[Install Motion Tools](motion_tools-0.21.0.zip) and open [Zero-Point-Review.blend](Zero-Point-Review.blend). In the 3D View press N → Motion Tools → Ghost Poses → Capture Ghosts. See the [guide, screenshot and test results](docs/ZERO_POINT.md).

## Optional mannequin practice scene

**Start with [Full-Body.blend](Full-Body.blend)** for the animated mannequin. Open the [rig guide](docs/FULL_BODY.md) for the 18 pose controls, finger joints and Key Full Pose. The older Footwork scene is a separate foot contact exercise.

![Full body rig](docs/full-body.png)

## Motion paths and foot contacts

[Installable ZIP](motion_tools-0.21.0.zip) · [Illustrated trajectory guide](docs/TRAJECTORIES.md) · [Implementation, release history and tests](docs/DEVELOPMENT.md) · [Trajectory evidence](evidence/TRAJECTORY.md)

**Try a before-and-after comparison.** Open the practice file after installation. In Motion Tools → Motion Trajectory choose Head and tail → Show Path → Pin as Reference. Follow the foot cleanup steps below, then click Refresh Path and the Peak button to inspect the largest change. Refresh after external edits. To change a pose, choose a whole frame and use Offset Current Pose on Copy.

![Trajectory comparison in Blender](docs/viewport.png)

## Install and try a sliding step

1. Install [motion_tools-0.21.0.zip](motion_tools-0.21.0.zip) through Preferences → Add-ons → menu → Install from Disk. Enable Motion Tools.
2. Open [Footwork.blend](Footwork.blend). Play the step and watch the shoe slide along the floor marks. The Foot IK bone is already active in Pose Mode.
3. Stop playback. Open the 3D View sidebar with N if hidden. Choose Motion Tools → Find Foot Contacts. The heel should register at 8–24 and the toe at 36–52. Click a triangle to jump to a plant. Uncheck any deliberate slide.
4. Choose **Lock Selected Plants on Copy** and replay the step. The original action stays available with a fake user. Use Undo immediately to revert.

### On a character

Select one free foot IK control in Pose Mode. The scan uses the preview range if active, otherwise the scene range. Use Custom range for shorter takes. Repeat for the other foot after checking the first result.

- **Contact settings** uses the control head for the heel and the tail for the toe by default. If those do not coincide with the sole, select heel and toe marker bones that follow the control. The solver checks that each active marker follows the correction. It can hold one pivot at a time while preserving the animated rotation and world height.
- **Floor Z** defaults to zero with a 0.04 Blender unit tolerance. The speed limit is 0.35 Blender units per second and the minimum duration is three frames. Tune these for the rig scale. A stationary flat floor is assumed. The scan cannot distinguish every intentional slide.
- **Force one plant** overrides detection for the specified range. Select Heel or Toe to override the pivot. Scan again after edits. **Blend frames** eases the XY correction around contact. Automatic blends stay inside the scanned range. Forced blends can affect that many frames before and after the range.
- **Keep location key values** protects original location key poses on the active control. Corrections fade around those poses. Drift can remain and fully keyed motion may have no editable gaps. Generated samples are exempt. Leave this off for dense mocap.
- **Manual head lock** retains the previous direct measurement and hard lock for a custom interval.

Changed local location channels are baked to linear whole-frame keys across their keyed spans and the processed interval plus guard frames. Subframe motion and tangent shapes can change outside the contact. Unchanged axes are skipped. The add-on rejects active NLA tracks, directly constrained controls, location drivers, locked axes and unsupported curves. Use a free IK target. It does not solve reach, knee popping, ground penetration, slopes or moving supports.

### Tests

Run `blender -b --factory-startup --python-exit-code 1 -P tests/smoke.py` and repeat with `tests/contact.py`, `tests/ik.py`, `tests/plants.py`, `tests/trajectory.py` and `tests/package.py`. The package test loads the built ZIP contents in a temporary directory and checks both shoe patches after reopening Footwork.blend. Blender 5.2.2 passed the moving-armature, rotating-parent and two-bone IK tests. The 24-frame parent test had a maximum matrix element error of 5.96e-8. Peak IK endpoint error was 2.53e-7 Blender units. Saving and reopening a temporary blend file retained the locked action and the original 0.04-unit slide. Background tests bypass the confirmation dialog and do not exercise interactive undo.

Rebuild with `blender -b --factory-startup --command extension build --source-dir motion_tools --output-dir .`. Run `python inventory.py` to refresh coverage.csv on this machine. Keep manual verification notes in ACTIONS.md.

## Reference investigation

Start with foot sliding during a planted step. The first decision is whether a simple world-space lock matches the reference well enough to be useful.

## Evidence from the installed Linux build

Root is `/home/gopik/.local/opt/cascadeur/cascadeur-linux`. Blender reports 5.2.2 LTS.

- **L1 · documented interface** — `resources/scripts/stubs/csc/tools/__init__.pyi` lines 762–803 describe FixFootTool.run and run_keep_key_frames for cleaning floor contacts over selected frames. The stub does not specify contact thresholds, target position, or which transforms stay fixed. Lines 216 onward document AutoPhysicTool separately.
- **L2 · static symbol inspection** — `nm -DC csc-lib/libtool_fix_foot.so` shows qml_register_types_FixFootTool at 0x13410. This identifies UI registration. See the [processor trace](evidence/TRACE.md) for libtools.so. Library SHA-256 is `f83ad70a68850e04fdc886bc40bd6bdc76e4d971faefa90d8c8dd406bc771f21`.
- **R1 · REA CLI 6.3.0 and Ghidra 12.1.2** — [ev_95690c8d3aaea05abbd029843f5fa4bb6a8f0b9f6d713317e697d4db57892f6a](evidence/fix-foot.json) confirms the x86-64 ELF overview and L2 digest. The CLI used GHIDRA_INSTALL_DIR=/opt/ghidra and JAVA_HOME=$HOME/.gradle/jdks/amazon_com_inc_-21-amd64-linux.2. The connected MCP session lacked the install path. Solver behavior remains unverified.

## First comparison

1. Animate a 24 fps step on a flat floor. Plant one foot on frames 8–16, slide it 4 cm horizontally during contact and lift it afterward. Include a key at frame 12. Save the original.
2. On separate copies run each Cascadeur cleanup mode over 8–16. Record settings, key times, world-space heel and toe positions and foot rotation before and after on frames 1–24. Normalize units and up axis. Check whether the middle key retains its time, value, or both.
3. Prototype a Blender Pose Mode operator on one selected foot IK control. Start with a manual contact interval and preview drift relative to frame 8. Test horizontal locking while preserving height and rotation. Apply to a duplicate action with undo. Treat this as a design hypothesis.
4. Measure maximum horizontal displacement from the first contact sample, verify the release and compare every outside frame. Aim for under 1 mm drift on the flat lock test and unchanged outside poses. Report reference differences separately. Repeat with a moving root to catch local-space errors.

Next, compare identical planted steps in both applications, including a mid-contact key and a release. See the [static trace](evidence/TRACE.md).
