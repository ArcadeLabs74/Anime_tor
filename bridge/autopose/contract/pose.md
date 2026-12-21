# pose.v1

One explicit preview per invocation. The transport is the installed script runner on 127.0.0.1:8765. No additional listener.

- Input limbs maps hand_l, hand_r, foot_l, foot_r to XYZ vectors from shoulder or hip to tip in that limb's lengths.
- Input moves maps each constrained tip, pelvis or head to a relative XYZ offset in left arm lengths. A zero vector pins the control. Omitted controls are released. At least one control moves.
- Output contains initial and solved positions in Manny units for the six controls plus upperarm_l, upperarm_r and neck_01. Length is the positive reference arm length. Resolve entities anew each call. All vectors have three finite numbers in Blender rig axes (Cascadeur x, minus z, y).
- One temporary tab per job. Poll queued jobs by returned ID without retrying a write. Discard the temporary scene on failure. Never apply an invalid response. Dry run through the status button only checks readiness. Each successful preview exposes the server job ID. Blender Keep is the explicit commit action.
