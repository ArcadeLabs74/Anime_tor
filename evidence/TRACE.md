# Foot cleanup · static trace

The installed x86-64 ELF library `csc-lib/libtools.so` has SHA-256 `56ad7cd20ad902a658dffc9ab51bc8d55f46921474bf49abc6487d3ce0e99bea`. Addresses below are ELF virtual addresses from nm -DSC and objdump -dC. They are not live process addresses.

## What the static evidence shows

- [Craft Anything triage](craft-foot.json) lists libtool_fix_foot.so among the dependencies. [Processor exports](craft-symbols.json) cover 35 matches for FixFootProcessor, including signatures mentioning the settings type.
- Tool::initActions at 0xc61970 calls addSceneAction twice. Tool::run and Tool::runKeepKeyFrames both call Core::run at call sites 0xc61cca and 0xc61e5f. The exact callback bindings are unresolved.
- Core::run at 0xc6f960 calls Core::process. In process, calls at 0xc6f859, 0xc6f881 and 0xc6f8a9 set the interval, get animation point data and apply results.
- Core::getAnimationPointsData at 0xc6e440 contains calls to processFootFiltering, calcPrimaryData, geometricFiltration and interpolateToKeys. Branches may skip stages.
- [Craft Anything depth-one graph](craft-group.json) (ev_333aae93d3f2200509c824cc157c87eebfa1eb8feab4378b67541a26340d1daf) resolves two direct calls from processGroup at 0xc78670. At 0xc786a9 it calls processAverageIntervalHorizontal and at 0xc786c4 it calls processAverageInterval. The latter contains calls to getVerticalTranslation and applyTranslationLocal at 0xc785e9 and 0xc78600.
- processGroupSimple at 0xc798f0 routes to applyTranslationForAverageOnEachFrame. keepKeyFramesLogic at 0xc78c60 calls keepKeyFramesLogicForInterval. These are separate entry points. Which options select each path still needs comparison.

## Open questions

The above is a partial static graph. Neither the precise anchor formula, contact classification, key preservation semantics nor the outputs of a running Cascadeur session have been verified. Motion Tools 0.2 uses a first-frame anchor chosen for the Blender test. It does not implement the reference's filtering, vertical correction or group rotation.

## Repeat on another build

Check the digest first. Resolve new addresses using the exported names when the build changes.

```bash
lib="$HOME/.local/opt/cascadeur/cascadeur-linux/csc-lib/libtools.so"
sha256sum "$lib"
~/.local/bin/craft-anything-cli --deep native-offered-symbols-list --path "$lib" --contains FixFootProcessor --limit 500
~/.local/bin/craft-anything-cli --deep native-call-graph-show "$lib" --address 0xc78670 --max-depth 1 --max-nodes 10
objdump -dC --start-address=0xc78540 --stop-address=0xc786e0 "$lib"
```

## REA follow-up

The REA function request for processGroup at Ghidra address 0xd78670 on libtools.so timed out during provider startup. No pseudocode or REA function evidence ID was returned. The static observations above use Craft Anything and GNU binutils.
