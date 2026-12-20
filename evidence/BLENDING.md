# Cascadeur interval comparison · Motion Tools 0.20

The [0.19 investigation](SEQUENCE.md) identified two copy paths in the shipped libraries. Its REA trace A, `ev_d005ecaf10f1b52775518e604bf9b340e37d3cc97a457a372ec2d44f815940d2`, only located the copier library. The [interval exports](sequence-interval.json), `ev_e695df866a2f61b5d715a480d481de11228ef50660289a7d4ba0566c1c1ff9d7`, and the accompanying disassembly suggested that copying layers and pasting a value across an interval are distinct operations. The following live tests exercise that distinction.

## Live test on one transform

The installed Cascadeur script service listed AnimationDataCopier and AnimationWithLayersCopier in job `82743e3f`. Each probe created a temporary scene, added one object, set linear keys and read the global position back after the operation. The script restored the previous tab and removed its own scratch scene. The before and after scene lists each contained one empty untitled scene. The script uses the app's copy buffers and can replace their current contents. No user scene was saved.

The source moved from X = 0 to X = 80 over frames 0–8. The destination already had keys at frames 12, 20 and 28. Both ends of each reported range are included.

| Tool and source | Measured destination |
|---|---|
| AnimationDataCopier, frame 0 current, frames 0–8 selected | Paste Into Interval gave X = 0 throughout 12–20 and in a second trial throughout 12–28 |
| AnimationDataCopier, frame 4 current, frames 0–8 selected | Paste Into Interval gave X = 40 throughout 12–20 |
| AnimationWithLayersCopier, Copy Interval on 0–8 | Paste Interval on 12–20 gave 0, 10, 20, 30, 40, 50, 60, 70, 80 |

[Raw samples](blend-cascadeur.json) from jobs `d7926bd5` and `048e48d2` include all 29 positions for each test. The [reproduction script](../tests/blend_cascadeur.py) reproduces the second job. Neighboring interpolated values also changed. On frame 9 the original value was 57.5, the pose paste produced 70 and the interval paste produced 60. The experiment did not inspect whether every sample became a key.

## Motion Tools root track

[Job f6dc4cce](blend-root.json) used the actual walk-to-run overlap, Blender frames 69–77. The [script](../tests/blend_root_cascadeur.py) uses centimetres and converts Blender XYZ to Cascadeur X, Z, −Y. It writes nine positions on frames 0–8 of one object and copies that interval to 12–20. The nine source and destination positions read back identically. Compared with Blender's regenerated positions the largest component difference was 0.0000163 cm or less, including conversion and rounding. The [package test](../tests/blend_package.py) checks the saved comparison whenever the preset is rebuilt.

This establishes that a sampled translation interval survived an equal-length copy in this installation. The Blender overlap search, pivot selection, quaternion interpolation, retargeted stance correction and turning logic are independent implementations. No matching full-body Cascadeur solve was run. Compare a shared rig with fixed and moving pivot modes, inspect rotations and protected keys, and repeat with foot cleanup toggled before claiming equivalent character motion.
