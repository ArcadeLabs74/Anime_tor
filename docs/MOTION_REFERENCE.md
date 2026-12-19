# CMU motion reference

[Benchmark script](../tests/motion_reference.py) · [Per-clip measurements and source hashes](../evidence/motion-reference.json)

The 0.15 Zero Point walk has almost the same median knee bend as the recorded walk. Its elbows, however, stay at one angle throughout the arm swing. The run also has constant elbow flexion and lacks the reference's large knee fold. These are useful places to inspect in side views.

## Measurements

Values in degrees show the 5th, 50th and 95th percentiles across sampled frames and both sides. Foot pitch span is the 95th minus the 5th percentile of the elevation angle from ankle to toe base. A span avoids comparing different skeletal offsets as if they were the same neutral pose.

| Take | Knee bend | Elbow bend | Foot pitch span |
|---|---|---|---:|
| CMU walk 02_01 | 12.7 / 31.3 / 71.3 | 11.7 / 26.3 / 66.7 | 84.7 |
| Zero Point grounded walk | 39.9 / 75.8 / 100.4 | 102.5 / 118.6 / 133.2 | 5.7 |
| Zero Point 0.15 corrected walk | 22.4 / 32.1 / 75.5 | 36.4 / 36.4 / 36.4 | 5.7 |
| CMU run 02_03 | 28.8 / 46.8 / 108.0 | 74.9 / 95.1 / 115.7 | 77.4 |
| Zero Point draft run | 41.9 / 72.4 / 95.7 | 114.9 / 126.4 / 135.2 | 0.0 |
| Zero Point 0.15 corrected run | 22.4 / 35.8 / 72.0 | 71.8 / 71.8 / 71.8 | 0.0 |
| CMU jumping reach 13_10 | 20.0 / 31.1 / 47.2 | 23.3 / 35.4 / 67.9 | 30.3 |
| Zero Point gravity-corrected jump | 30.0 / 77.4 / 105.4 | 68.2 / 81.7 / 98.4 | 8.4 |

The mean absolute difference between the three knee percentiles and the corresponding reference was 33.62° before walk correction and 4.91° afterward. In the run it increased from 17.00° to 17.79°. The jump comparison includes a landing estimate. Peak knee bend in the first 13 samples from landing was 37.68° for the recorded reach and 98.14° for the character. A reach and a tucked broad jump serve different purposes. Matching those values directly could spoil the intended pose.

## Scope and provenance

Motion data comes from the [Carnegie Mellon University Graphics Lab Motion Capture Database](https://mocap.cs.cmu.edu/), supported by NSF grant 0196217. CMU identifies subject 2's first trial as a [walk](https://mocap.cs.cmu.edu/search.php?maincat=3&subcat=2) and third as a [run or jog](https://mocap.cs.cmu.edu/search.php?maincat=3&subcat=1). The [BVH mirror](https://github.com/una-dinosauria/cmu-mocap/tree/master/data) provides the converted clips. Subject 13 trial 10 also appears in the project's [training data](TRAINING.md), so this is a descriptive comparison with three individual clips. It cannot establish model generalization or anatomical limits.

The script imports the BVH skeleton directly at 30 fps, omits three initial scene frames, and measures the angle between successive upper and lower limb segments. Straight limbs have zero bend. Blender reports zero-length auxiliary nodes during import. Angles use joint heads, with the hips and hands serving only as endpoints where applicable. The jump window starts 20 frames before the highest simultaneous clearance and ends 12 frames after estimated landing. Clearance is the lowest height of both ankles and toe bases above their respective fifth-percentile heights, divided by median leg length. Landing is the first sample after that peak below 4% of leg length.

Step heights, direction, speeds, proportions and jump goals differ. Angular percentiles cannot detect backward knees, foot sliding, phase errors or collisions. Inspect the motion from several views and keep directional joint checks alongside this report. The JSON records raw pitch quantile differences for diagnostics, which include rig-dependent offsets.

## Reproduce

Run from the project root. Raw BVHs remain outside the kit. The script checks each SHA-256 before importing. Use a separate Blender process because the script switches scenes.

```bash
mkdir -p /tmp/mt-reference
for clip in 02_01 02_03 13_10; do
  curl -fsSL "https://raw.githubusercontent.com/una-dinosauria/cmu-mocap/master/data/0${clip%_*}/${clip}.bvh" -o "/tmp/mt-reference/ref${clip}.bvh"
done
ALSOFT_DRIVERS=null blender -b --factory-startup -Y -t 2 --python-exit-code 1 -P tests/motion_reference.py -- /tmp/mt-reference --output /tmp/mt-reference/report.json
```

Append one or more `--extra walk path.blend 'Action name'` options, replacing `walk` with `run` or `jump` where appropriate. Each blend file should open with the armature selected and a 30 fps timeline set to the action's intended range.
