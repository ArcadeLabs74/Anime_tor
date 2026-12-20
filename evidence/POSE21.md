# Five AutoPosing edits in Cascadeur and Blender

[Live results](pose21-cascadeur.json) · [Cascadeur script](../tests/pose21_cascadeur.py) · [Blender measurements](../docs/pose21-results.json) · [Demo](../docs/multi-pose.mp4)

The Cascadeur script server ran job `1a898263` on the local UE5 Manny sample in a disposable scene. The script used the AutoPosing tool and domain entity positions. Each trial started with planted feet and lowered hands, applied the requested offsets and locks, recorded all six positions, rolled back and checked restoration. The script returned to the original tab and removed the temporary one. To repeat, run the script through the Cascadeur server with the installed sample path adjusted for your system.

The [Blender generator](../tests/pose21_demo.py) used the same moves and pins on Zero Point from frame 1 of Rhythm Jump. Offsets scale with the sum of upper and lower left arm lengths on each rig. Cascadeur coordinates map to Blender as (x, −z, y). Controller placement, anatomy and starting poses differ. These are five behavioral observations on two rigs. They cannot establish solver equivalence or rank general animation quality.

## At full displacement

Values are percentages of arm length. Target error is the largest distance from a requested moving point to its goal. Pin error is the largest distance a pinned point traveled. Head gap is the distance between the two normalized head displacement vectors. Blender samples are taken at frames 18, 63, 108, 153 and 198. Values below 0.001% are grouped.

| Edit | Blender target | Blender pin | Cascadeur target | Cascadeur pin | Head gap |
|---|---:|---:|---:|---:|---:|
| Two hands | 0.0016% | <0.001% | <0.001% | <0.001% | 4.67% |
| Fixed pelvis | 0.0014% | <0.001% | <0.001% | <0.001% | 0.38% |
| Step and reach | <0.001% | <0.001% | <0.001% | <0.001% | 13.94% |
| Head and hand | 0.0064% | <0.001% | 0.551% | <0.001% | 0.55% |
| Crouch | <0.001% | <0.001% | 7.842% | 1.516% | 9.88% |

The fixed-pelvis reach gave the closest head response. During the step, Zero Point leaned farther forward and Manny moved the head farther toward the supporting foot. For the crouch the requested vertical drop was 17% of arm length. Zero Point reached that drop and Manny dropped about 9.6%. The next comparison should match the starting joint angles, mirror the step, vary its height and measure the relationship between the supporting ankle, pelvis and head before tuning body follow.
