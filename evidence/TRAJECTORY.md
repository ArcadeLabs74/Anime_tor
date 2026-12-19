# Trajectory investigation · 0.4.0

The [local catalog](../coverage.csv) contains 30 TrajectoryTool actions. The [Craft Anything symbol record](trajectory-core.json) has evidence ID ev_a0f7d56ff0ebda23c0a2060bdd33f51900ca00cb6903b632f985e6768162caff. It contains all 74 exported symbol matches for the substring 10trajectory4Core in this build of libtools.so. These include related signatures and duplicate names. They are not 74 separate features.

The library SHA-256 is 56ad7cd20ad902a658dffc9ab51bc8d55f46921474bf49abc6487d3ce0e99bea. Reproduce with the following local command and use c++filt to read individual names.

```bash
~/.local/bin/craft-anything-cli --deep native-offered-symbols-list --path "$HOME/.local/opt/cascadeur/cascadeur-linux/csc-lib/libtools.so" --contains 10trajectory4Core --limit 1500
```

## Observations and Blender scope

| Demangled function and ELF address | Blender treatment | Gap |
|---|---|---|
| getFramePoints at 0x737d70 and setFixedInterval at 0x735ab0 | Whole-frame sampling and inclusive custom range | Exact interval semantics unresolved |
| getOnlyParents at 0x737390 | Head and parent in world space | Multiple parent hierarchy levels untested |
| addFixedObject at 0x7357e0 | One pin for comparing snapshots of a single target | No multi-object fixed set |
| refreshEditorPoints at 0x7361a0 and onModifyData at 0x736260 | Manual refresh and automatic refresh after the extension's offset operation | No continuous tracking of arbitrary edits |
| setLinkVelocities at 0x738200 and resetSelectedVelocities at 0x738990 | Deferred | No velocity or tangent handles |
| setRelativeToPivotEnabled at 0x738040 | Deferred | World space only |

The symbol names and UI identifiers are static observations. The Blender choices are independent implementations. A reference session has not established identical output or input behavior. The action checklist stays open pending comparison.

## Next reference checks

Use the same sampling rate, units, axis conversion and pivot on both sides. Compare one translating control and one rotating child. Record head and tail positions with a cropped interval, an animated parent and an unkeyed midpoint. Check tangent edits, fixed selections and changes of active layer separately. Record disagreements before closing individual action entries.
