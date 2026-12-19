# Hand reach proposals · developer interface

Auto Pose defaults to geometry. In 0.11.0 the [experimental learned mode](LEARNED.md) uses local weights with NumPy or an available ONNX Runtime. No Rust dependency or network request is required. The [provider contract](../motion_tools/proposals.py) lets a developer pass a local predictor to [Solve](../motion_tools/posing.py) in a test or future integration.

## Contract

Create `Solve(context, provider=adapter)` on a whole frame with a hand IK control active. Its preview calls `adapter.predict(features)` for a nonzero hand drag. Input is an immutable tuple of 34 finite numbers. Coordinates use armature axes and active arm length as the unit. Keep this order when exporting a future model.

| Indices | Values |
|---|---|
| 0–2 | Active hand index (left 0, right 1), body follow, spine lean |
| 3–5 | Requested XYZ hand displacement |
| 6–17 | Left shoulder, right shoulder, left hip, right hip XYZ relative to the spine pivot |
| 18–29 | Corresponding wrist and ankle goal XYZ relative to the same pivot |
| 30–33 | Two arm and two leg chain lengths divided by active arm length |

Return three finite components of proposed COG displacement in the same units. The adapter receives no Blender objects. An exception, invalid shape, nonfinite result, displacement over 0.24 armature units or failed reach projection triggers geometric fallback. Inspect `solver.proposal_status`. The geometric solver computes spine response and enforces endpoint reach. Preview verifies the evaluated pose. Restore the preview in a finally block when benchmarking. Terrain and box clearance remain separate passes.

## Baseline for 0.11.0

Run [the benchmark](../tests/proposal_package.py) with [the terrain demo](../Zero-Point-Terrain.blend) using the commands in [the terrain guide](TERRAIN.md). It checks a reach, crouch, off-balance lean, step and asymmetric stance. Each pose uses geometry, a fixed test displacement and four failure fixtures. All 30 previews passed the endpoint tolerance of 0.0005 BU. A fixed suggestion exercises the integration only. These tests do not establish improved pose quality.

For future third-party models, confirm model licensing, skeleton and coordinate compatibility. Compare the same drags with geometry using endpoint error, body travel, foot slip, joint angles, collision count and latency. Add continuous drag sequences to measure jitter and collect animator ratings before making a model the default. A full-pose or temporal model will need a different contract.
