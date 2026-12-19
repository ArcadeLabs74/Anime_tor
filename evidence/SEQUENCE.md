# Cascadeur reference check · Motion Tools 0.19

The Blender sequencer combines clip placement, transition timing and foot contact handling. The installed Cascadeur build provides useful comparison points for each operation. This investigation did not establish an equivalent one-click sequence command, its numerical output or its defaults. The [action checklist](../ACTIONS.md) stays open.

## Findings

| Question | Evidence from the local installation | What to compare in Blender |
|---|---|---|
| Which frames are copied? | The shipped Python stubs in `resources/scripts/stubs/csc/tools/__init__.pyi` lines 877–950 distinguish paste into the selected interval from copying and pasting an interval including layers. Static trace B finds separate paths for those operations. | Record the exact first and last affected keys, including any overlap. Keep the source clips available. The sequencer produces a new action, without attempting a layered clipboard. |
| How can the next clip be aligned? | German UI catalog D describes world, parent-local and pivot-relative transforms. Pivot motion can be sampled once or across the interval. Paste strength is a percentage. | Compare forward translation against a fixed pivot first. Test moving pivots, heading changes and per-axis masks separately. An offset in one direction establishes no general pivot equivalence. |
| What guides the transition? | Lines 818–852 of the same stubs document at least two selected keys for inbetweening. Motion generation separately accepts a captured reference. The companion `inbetweening.pyi` lines 12–25 describe reference capture. Trace C confirms a path from the current scene to reference data. | Record source poses, elapsed time and root travel across each join. Any Blender interpolation or overlap weighting is an independent design choice. A paste strength percentage does not establish a crossfade function. |
| When are contacts corrected? | Catalog D describes optional fulcrum motion cleanup on an updated AI interval. Trace C shows key queries in a foot correction routine. | Check each planted foot through the join. Preserve intentional flight, then measure landing and recovery. The call conditions and protected key policy remain unresolved. |

## Evidence ledger

The local x86-64 Linux executable contains the string `2026.3.2` at file offset `0x56b43`. Its SHA-256 is `3d9a6aa4fd3faedf4671ce3210b77a5ef8cf8bf26f3cd74ac2d4773f26328549`. The version string is a build clue. No running application, license tier, enabled modules or scene were observed. The addresses below are linked ELF addresses from GNU objdump except for the REA address in A.

**A · REA with Ghidra 12.1.2.** [Copier trace](sequence-copier-rea.json) `ev_d005ecaf10f1b52775518e604bf9b340e37d3cc97a457a372ec2d44f815940d2`. Opening `csc-lib/libtool_copiers.so` and running `trace_feature` with the literal query `Copier` found the library name at analysis address `0x10171a` and zero references. This bounded search left the implementation unresolved. The next two traces use exported symbols in the separate `libtools.so` and direct disassembly.

**B · Interval trace.** [Craft Anything symbol record](sequence-interval.json) `ev_e695df866a2f61b5d715a480d481de11228ef50660289a7d4ba0566c1c1ff9d7`. All 14 export matches for `25AnimationWithLayersCopier` are retained. The presenter calls domain copy at `0xd3bcd8` and paste at `0xd3c060` via PLT. The domain copy at `0xd4a570` uses a rectangular selection and stores a layers-and-animation buffer. Domain paste at `0xd4a630` calls `framesToChange` at `0xd4a68a`, checks for empty frame indices at `0xd4a697`, obtains paste changes at `0xd4a98a` and has a scene session call at `0xd4ac1f`. Separately, `AnimationDataCopier::paste` contains calls to `fromRangeHalfOpen` at `0xd4919a` and `intersectIndices` at `0xd491de`. The latter calls alone cannot establish the user-facing endpoint convention.

**C · Inbetweening trace.** [Craft Anything symbol record](sequence-action.json) `ev_609a3f6182d3b14d1a99260e4ca6d97fae539b21be0c451f2863ba1dc48daec6`. All 15 export matches for `12inbetweening16SingleActionBase` are retained. In `SingleActionBase::run`, calls check frame indices at `0xd0860a` and apply new positions at `0xd08638`. An indirect call between them remains unresolved. The separate `callFixFoot` routine at `0xd093e0` queries `Viewer::isKey` at `0xd09456` and `0xd094b6`. No unconditional execution is inferred. For reference capture, direct disassembly shows `selectRootMotionReference` calling `currentScene` at `0xcf5480` and `fillRootMotionReference` at `0xcf54d5`. The latter contains a call to `RootMotion::fillReference` at `0xcf485d`.

**D · Shipped UI descriptions.** The [local catalog](../coverage.csv) indexes the control IDs. The German Qt catalog, SHA-256 `14c4b2ef1cae954878adfd0412e5be64fa5fe3edfd4f1fe490406ec7524f6a5a`, supplies the descriptions summarized above. Labels describe intended controls. They cannot verify runtime behavior.

## Reproduce the static observations

Run REA `open_binary` on the absolute path of `csc-lib/libtool_copiers.so` with provider `ghidra`, then `trace_feature` with query `Copier` and `close_binary`. Reproduce the companion inspections with the following commands.

```bash
cd "$HOME/.local/opt/cascadeur/cascadeur-linux"
sha256sum cascadeur csc-lib/libtool_copiers.so csc-lib/libtools.so resources/translations/app_de_DE.qm
strings -t x cascadeur | grep -F 2026.3.2
for pattern in 25AnimationWithLayersCopier 12inbetweening16SingleActionBase
do
  "$HOME/.local/bin/craft-anything-cli" --deep native-offered-symbols-list --path "$PWD/csc-lib/libtools.so" --contains "$pattern" --limit 50
done
for span in d3bbd0-d3c065 d4a570-d4ac24 d49110-d491e3 d085f0-d08640 d093e0-d09560 cf5470-cf54f0 cf47a0-cf4870
do
  objdump -dC --start-address="0x${span%-*}" --stop-address="0x${span#*-}" csc-lib/libtools.so | grep -E 'call |^[a-f0-9]+ '
done
/usr/lib/qt6/bin/lconvert -i resources/translations/app_de_DE.qm -of ts | grep -A8 -E 'TooltipDescriptions\.(Copier/(Mode|Pivot|Factor)|Inbetweening/Use)'
```

## Outstanding controlled comparison

1. Use the same forward-facing character proportions, clip samples, frame rate, units and flat floor in both tools. Record version, axis conversion, enabled modules, active layers and the exact source and destination keys.
2. Start with one planted walk-to-run join. In Cascadeur test a fixed pivot and full paste strength, then compare a moving pivot with everything else held constant. Record the first and last changed samples and whether layered keys survive.
3. Repeat across the jump takeoff and landing. Compare the selected-key transition with cleanup disabled and enabled. Keep a copy before each operation. Capture the stop separately to measure residual drift.
4. Compare pelvis position and velocity, joint rotations, heel and toe displacement during each support interval, clearance during flight and touchdown frame at whole and half frames. Record warnings, undo and source preservation. Resolve discrepancies before marking any reference action complete.
