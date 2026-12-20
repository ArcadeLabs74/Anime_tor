# Full body · Motion Tools 0.5.0

[Animated Blender scene](../Full-Body.blend) · [Installable ZIP](../motion_tools-0.21.0.zip) · [All guides](../README.md)

![Full-body mannequin in Pose Mode](full-body.png)

## Try the animated rig

Open Full-Body.blend and press Space. The character starts in a ready stance, transfers weight onto its left foot at frame 13, passes through the center at 25, and transfers onto its right foot at 37. Frame 49 repeats the first pose. The body, IK and animation work with native Blender data even without the add-on.

For the extra controls, install the ZIP via Preferences → Add-ons → menu → Install from Disk. Enable Motion Tools. Press N over the 3D View and choose Motion Tools → Full Body. The character opens in Pose Mode. If you see the older shoe exercise, open Full-Body.blend instead of Footwork.blend.

## Make a fresh performance

1. In Object Mode place the 3D cursor on an empty patch of floor. **Add Full Body** puts a neutral mannequin there and switches to Pose Mode. Existing objects remain, so avoid the startup cube.
2. On frame 1 choose **Key Full Pose**. This creates an action. On frame 13 select the pelvis ring and use G then Z to lower it slightly. The feet stay in place while the knees bend.
3. Select a hand sphere. Use G to move the hand and R to orient it. Move the elbow diamond to steer the bend. Choose **Key Full Pose** again. Scrub between frames 1 and 13.
4. Use **Show Path** to inspect the active control. For ordinary individual edits you can use Blender's I key and key only the selected channels. Key Full Pose writes the main controls' location, rotation and scale plus the finger rotations at the current frame on the active action.

## Control map

| What you see | How to use it |
|---|---|
| Large green floor ring | Move or rotate the entire rig, including all IK targets |
| Pelvis, spine and chest rings | Move the pelvis for body weight. Rotate the spine and chest for lean and twist |
| Neck and head rings | Rotate to aim the head |
| Two small collarbone spheres | Rotate to shrug or bring the shoulders forward |
| Hand spheres and foot outlines | Translate the paired two-bone IK targets. Rotate to orient the hands and feet |
| Knee and elbow diamonds | Move the pole target to change the bend direction |
| Toe rings | Rotate the forefoot independently |
| Fingers toggle | Reveal three joints on each thumb and finger. Select and rotate them in Pose Mode |
| Skeleton toggle | Show the deform chains beneath the controls. Use the IK controls for posing |

Cyan indicates the character's left, orange the right, green the center. The active control is white. Enable viewport overlays and bone display if the shapes disappear. Select the armature and switch back to Pose Mode if needed.

![Skeleton visible on the left-support pose](full-skeleton.png)

## Scope and checks

The rig contains 62 bones, including 18 custom control shapes, 30 finger joints, 12 limb and hand/foot bones and two ankle helpers. A single segmented mesh uses rigid vertex groups and an armature modifier. Each hand and foot uses a two-bone, non-stretch IK chain, a pole and a rotation constraint. Stretching beyond reach can separate the control from the limb. This version has no automatic balance, automatic body follow, IK/FK switching, facial rig or auto-fitting to an imported mesh. The segment joints can separate in extreme poses.

[Builder](../motion_tools/character.py) provides motion_tools.character and motion_tools.key_body. [Scene generator](../tests/full_body.py) overwrites Full-Body.blend when run in a fresh Blender process. It verifies rest alignment and checks all four IK endpoints across 49 frames. The observed peak endpoint error in Blender 5.2.2 was 0.00000305 BU. [Package test](../tests/full_package.py) verifies cursor placement, mesh binding, pose keying at two times, saved shapes, motion path and plant scan. [Viewport fixture](../tests/full_view.py) captures two screenshots and quits its dedicated Blender process. The screenshots use a wider view than the final scene.
