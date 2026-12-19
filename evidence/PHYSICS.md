# Physics reference ledger · 0.8.0

Two REA CLI static overviews used Ghidra 12.1.2 on the local x86-64 ELF libraries under the supplied Cascadeur installation. The JSON records contain the target hashes, tool profiles, segment inventory and limitations.

| Artifact | Evidence ID |
|---|---|
| [libtool_auto_physics.so](auto-physics-rea.json) | ev_0603efb9cff3c8da31377b46d8f9cd1124fdbbe41eb8de97d0d1ccbf1ccf9ccd |
| [libtool_ballistic_trajectory.so](ballistic-rea.json) | ev_7b136a1bcc051bf4d48f5540aafe28ff2600cbb1fbcdcd751642920b0d341c06 |

The local [catalog](../coverage.csv) lists actions for adding a ballistic trajectory, snapping centers of mass and applying Auto Physics. The supplied AutoPhysicTool stub describes separate keys-only and all-frame choices. The library overviews establish artifact identity. They do not establish exact algorithms, mass parameters, collision behavior or the reference application's output.

[Motion Tools](../docs/PHYSICS_ENGINE.md) implements an independent point-mass estimate, static support check and constant-gravity translation. A controlled comparison would need matched rigs, units, floor definition, frame interval and scene gravity, followed by per-frame position and orientation comparisons. Keep the reference action checks open until those measurements exist. Angular momentum, rotation ghosts, solver priority, frozen physics, rigid contacts and keys-only application remain unresolved.
