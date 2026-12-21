# Cascadeur AutoPosing in Blender

The user confirmed their authorized local Cascadeur installation and approved use of the built-in script server on temporary Manny scenes for Blender interoperability. This is a private local integration. It uses the vendor API and no extracted engine or model weights.

## Data map

- The installed Cascadeur 2026.3.2 executable is at ~/.local/opt/cascadeur/cascadeur-linux/cascadeur. Its bundled resources/scripts/python/scripts/mcp/script_server/README.md documents loopback port 8765, GET /health, POST /run and GET /result/{job}. The service returns the executable location and scene state. Use the [vendor Python API](https://cascadeur.com/python-api/) inside that process.
- The sample at samples/UE5_Manny.casc is read via csc.app.ProjectLoader in a new application scene. The domain scene owns transient AutoPosingLink entities, addressed by MainPoint names at frame 0. No database or animation export is required. See bridge/live.py, tests/pose21_cascadeur.py and evidence/pose21-cascadeur.json.
- The client sends four current limb vectors and six possible offsets using contract/pose.md. Only the scratch scene receives writes via Strategy.update and store_entity_data. Roll back before removing the temporary tab. Restore the original tab. No project saves. Health and resulting positions are read-only. Unsupported mappings are errors.
- In Blender the Advanced Auto Pose panel explicitly requests one preview. Use the solver response as the preferred movement in motion_tools/multipose.py. Blender IK keeps user goals and applies feasibility checks. The action copy is the preview transaction. Keep or discard it with the existing buttons. No automatic writes during selection, redraw, file load or timeline playback.

## Use it

1. In Cascadeur choose MCP → Start script server. Leave a normal scene open and finish any modal operation. Only run the script server while you are using the bridge.
2. For a session-only demo, run `bridge/autopose/open_demo.sh` from this checkout. It copies Zero-Point-Multi-Pose.blend to a temporary directory, loads Motion Tools for this session and requests a two-hand preview. Use Save As to keep a demonstration. For regular use install motion_tools-0.24.0.zip with Blender's Install from Disk command. It uses the existing motion_tools extension ID. Enable only one version.
3. In Blender 5.2 select the editable Zero Point armature with a keyed action and full arm and leg IK. Stop playback at a whole frame. Open the 3D View sidebar with N, then Motion Tools → Advanced Auto Pose. If a preview is already open, Keep pose or Discard first.
4. Select Both hands or Step + reach, or set Move, Pin, World pin or Object targets individually. Check connection, then Preview with Cascadeur. Expect a few seconds for the scratch tab. Leave Cascadeur alone during the call. The version and job ID identify a live solve. Preview pose on copy continues to use the original local solver. The older Drag to Pose operator remains local.
5. Keep pose retains the duplicate action. Discard returns to the original. If the server is unavailable, or the local bend, pin or floor constraints reject the result, no preview is committed. Reduce offsets or release a pin. Stop the Cascadeur script server from its MCP menu after use.

## Select and drag

Run `bridge/autopose/open_demo.sh --drag` to start a disposable scene with the handles enabled. In a regular session use Pose Mode → N → Motion Tools → Advanced Auto Pose → Cascadeur · Select & Drag. Enable viewport gizmos and the control bone collections.

Left-drag a cyan wrist or ankle ring or the orange pelvis ring. The other hands and feet stay pinned. The handles ignore the manual target rows and leave those settings unchanged. Drag in the view plane, use X, Y or Z to constrain the offset, or orbit first for depth. Esc cancels the local preview. Releasing after a drag sends one solve and Blender may pause for a few seconds. Choose Keep pose or Discard before the next drag. Clicking without moving only selects.

Test a simulated hand drag in a separate Blender window from the project root with Cascadeur idle. The test includes Esc, live release and Discard and quits that test window.

```sh
blender --factory-startup --disable-autoexec --enable-event-simulate Zero-Point-Multi-Pose.blend --python bridge/autopose/open_demo.py --python bridge/autopose/check_drag.py -- --drag
```

## Mapping and tests

Four limb vectors use the evaluated lower-bone tails relative to their upper-bone heads, divided by the corresponding two bone lengths. The client transforms Blender world targets to armature space before sending offsets. The fixed server adapter seeds the four Manny extremities, releases unspecified controls, solves the requested goals on frame zero and returns initial and final geometry. The client transfers pelvis displacement, torso and head direction changes and free limb translations. Local constraints can adjust those suggestions, and Blender IK resolves elbows and knees. The reported error measures requested Blender targets and pins, not agreement of every bone with Manny.

Live test command on Linux with Cascadeur idle:

```bash
ALSOFT_DRIVERS=null blender -b --factory-startup --python-exit-code 1 --python bridge/autopose/check.py
```

Tested with Cascadeur 2026.3.2 and Blender 5.2.2 on 2026-12-21. The five scripted cases below use 65% of the offsets from evidence/pose21-cascadeur.json. The check verifies the restoration of the original action, pose, action count and Cascadeur scene list after every discard.

| Test | Cascadeur job | Maximum Blender control error (BU) |
| --- | --- | ---: |
| Two hands | 28cf6225 | 0.00000148 |
| Fixed pelvis | e18b16dc | 0.00000150 |
| Step and reach | 19fc4db4 | 0.00000099 |
| Head and hand | 75805a5f | 0.00000650 |
| Crouch | dcdcbb65 | 0.00000024 |

A separate reach passed Keep. The live Blender demo received job 5451747b and reported 0.00001174 BU. The packaged extension also passed the existing pose21_package.py checks adapted to the new ZIP (225 frames and 224 half frames).

## Manual joint animation

Run `bridge/autopose/open_demo.sh --bones` for a separate session on a temporary copy. Save As to retain your work. For an existing Zero Point action enter Pose Mode and open N → Bones → Bones & Fingers. Finish any pending preview first.

- Show all bones reveals the armature, clears bone visibility and selection restrictions, and uses octahedral bones in front of the mesh. It switches off the five Cascadeur handles. The Bone picker lists the rig by collection. Constraints, locks and skin weights stay intact. Export helpers and IK-driven bones may follow their controllers.
- Focus left or Focus right isolates a hand. Pick joint 1, 2 or 3 from base to tip. Use R in the viewport or adjust Local step and click a signed axis to rotate the active joint. The step defaults to 1 degree and goes down to 0.01 degree. For a trigger pull, key the relaxed index finger first, move ahead on the timeline, bend the middle joint and key again.
- Key selected rotations writes to the current action. Key each edited joint before changing frames or solving. For translated weapon or IK controls use Blender's location and rotation keying. Use Full body to restore all 79 bones before switching to Motion Tools → Advanced Auto Pose → Cascadeur · Select & Drag.
- Manual joint editing works without Cascadeur. The five bridge handles still require the local server.

Run the joint and mesh deformation tests in background Blender. Append `--live` to include the local Cascadeur preview and discard test.

```sh
blender -b --factory-startup Zero-Point-Multi-Pose.blend --python-exit-code 1 --python bridge/autopose/open_demo.py --python bridge/autopose/check_bones.py -- --bones
```
