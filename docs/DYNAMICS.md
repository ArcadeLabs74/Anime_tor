# Zero Point · Balance and collisions

Install [Motion Tools 0.9.0](../motion_tools-0.21.0.zip) through Blender Preferences → Add-ons → Install from Disk. Open [Zero-Point-Balance.blend](../Zero-Point-Balance.blend). Select the Zero Point armature, press **N** in the 3D View and open **Motion Tools → Balance and Collisions**. The tools use the Zero Point control names and full IK. The practice mannequin uses a different rig.

## Compare the three saved actions

Press Space to play. To switch takes, use the Dope Sheet in Action Editor mode with the armature selected. Scan again after changing takes or editing keys.

| Action | What to look for | Frames outside support | Reported box overlaps |
|---|---|---:|---|
| Lean &#124; Draft | The body moves too far during the lean | 17 of 45 | Left hand 13–32, forearm 17–28 |
| Lean &#124; Balanced | Opens here. The wrists and ankles stay on their original paths | 0 of 45 | Left hand 13–32, forearm 18–27 |
| Lean &#124; Hand clear | The left wrist diverts around the practice box | 0 of 45 | None |

These counts apply to the saved clip at default settings. The original character file remains separate. The practice box is a wire guide excluded from rendering.

## Reproduce the edits

1. Select **Lean | Draft**, set frames **1–45**, keep **Practice obstacle** in **Box obstacle** and click **Scan Balance and Contacts**. Click **Lowest** to inspect the worst signed margin. A negative value places the predicted mass point outside the support polygon. Frames without a valid polygon are excluded.
2. Choose **Balance body → Preview Body Shift**. At frame 15, compare the cyan source and gold trial paths. Preview leaves the character on the current action. Click **Apply on Action Copy** to play the correction. The original action is retained.

![Draft balance preview at frame 15](balance.png)

3. Inspect the red contact markers at frame 23. Click a peak button to jump to the largest reported overlap in an interval. The body pass deliberately preserves the hand path. If the hand is meant to grip the object, stop here.

![Hand and forearm overlap after body correction](collision.png)

4. For an unwanted overlap, choose **Clear left hand → Preview Hand Clearance**. The interval list still describes the source. **Preview overlaps** describes the trial. Apply on a copy, then play through the approach and release. **Clear** removes the analysis display. To return to an earlier take, select its action.

![Left wrist preview and zero trial overlaps](clearance.png)

## Adjustments and limits

- **Balance body** moves CTRL_COG horizontally. Compensation defaults to 96%, support inset to 30% and maximum shift to 0.14 Blender units (BU). Reduce the shift for subtler motion. The [Auto Physics](PHYSICS.md) floor, segment weights, gravity and range are shared.
- **Radius** scales the body capsules. **Ignore** suppresses small overlaps up to 0.008 BU by default. Self and floor checks can be toggled separately. A rotated or concave object can give false positives because the obstacle uses a world-axis bounding box. The depth estimate saturates at the capsule radius inside the box.
- **Clear left hand** and **Clear right hand** try six world-axis directions against one box, preferring smaller total squared movement. Defaults are a 0.01 BU extra gap, six blend frames and a 0.20 BU wrist limit. The gap guides the target. Acceptance checks the overlap threshold. Leave a clear frame at both ends, disable weapon follow on that wrist and start within reach. If no trial passes, adjust the pose or extend the range. The solver considers every flagged interval on the selected side in that range.
- Use 3–601 whole frames. Dense location keys can change tangents and subframe motion. Inspect between frames and near range boundaries. The checks cannot guarantee skin clearance, physical stability or continuous contact. The tool does not solve terrain, fingers, load-bearing hands or multi-object paths.

## How the checks work

[Balance and collision code](../motion_tools/dynamics.py) samples the evaluated rig. It predicts the horizontal mass point as `COM.xy + velocity.xy * sqrt(height / gravity)` using centered differences internally and one-sided estimates at the ends. The excess score is the square root of the summed squared negative margins. This approximation uses foot support and omits angular momentum and contact forces.

The body pass filters a shift toward an inset support polygon, smooths it, tapers at boundaries and limits displacement by limb reach. It retries at reduced strength if necessary. Acceptance requires an improved score without increasing the outside count. The [wrist pass](../motion_tools/clearance.py) blends a displacement before and after each contact and rejects remaining selected hand or forearm box alerts. It permits at most 0.0001 BU score increase and no additional outside frames.

Both passes evaluate a temporary action. They check wrist and ankle targets within 0.0005 BU, preserve the presence of support and reject increases over 0.001 BU in reported overlap depth. Apply repeats the evaluation and compares with preview. Preview again if the scene changes.

## Verification and provenance

Blender 5.2.2 LTS on the 79-bone Zero Point demo measured a body shift of 0.11623 BU, maximum endpoint drift of 0.000047 BU and excess score of 0.39830 → 0. The corrected minimum margin was only +0.00134 BU. The separate wrist pass moved the left wrist up to 0.11933 BU. [Packaged regression tests](../tests/balance_package.py) compare the saved result with a fresh solve, check action retention and time restoration at frame 15.25, and exercise self, floor and box geometry. The saved example tests the left hand. A separate test moved the box in memory to (-0.13, -0.32, 1.08) BU. The right wrist shifted up to 0.04258 BU, clearing both right-side warnings on frames 15–30 without adding outside frames.

REA and Ghidra 12.1.2 provided static module records for [Fix Collisions](../evidence/fix-collisions-rea.json) and [Collision Shape Editor](../evidence/collision-shape-rea.json). They document module identity and layout. The Blender calculations are independent approximations. No runtime equivalence with Cascadeur was established.

Run from the extracted kit directory. The demo builder replaces the generated balance demo, so save personal edits elsewhere first. The viewport script captures the three illustrations and exits its Blender process.

```bash
blender -b --factory-startup --command extension build --source-dir motion_tools --output-dir .
blender -b --factory-startup --command extension validate motion_tools-0.21.0.zip
blender -b --factory-startup -Y Zero-Point-Jump.blend --python-exit-code 1 -P tests/balance_demo.py
blender -b --factory-startup -Y Zero-Point-Balance.blend --python-exit-code 1 -P tests/balance_package.py
blender --factory-startup -Y -p 50 50 1400 940 "$PWD/Zero-Point-Balance.blend" -P "$PWD/tests/balance_view.py"
python3 tests/release_kit.py
```
