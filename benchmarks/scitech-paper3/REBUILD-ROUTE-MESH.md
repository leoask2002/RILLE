# Rebuild the exact Paper 3 route mesh

The 200 m route uses a 665 × 911 heightfield at 0.2 m spacing in the Atlas-039 frame. Its samples are 4 × 4 means of the inherited elevation grid. The [source pins](route-mesh-source-pins.json) identify the 80 ground tiles that intersect the crop, their internal paths and SHA-256 values, and the route and transport pins.

All 80 tiles are in `atlas039-frozen-01.zip` from the [controlled Atlas-039 handoff](https://app.notion.com/p/42b26b72ec878057b1b7f6b9063da871). Keep the original ZIP filename to check its whole-archive hash. The rebuilder reads the selected members directly and verifies each one. An installed [Atlas-039 bundle](../../docs/atlas039-reproduction.md) can be used in place of the ZIP. An authorized subset ZIP with the same member paths also works.

Use the [Windows Python 3.12 and NumPy 2.2.6 evaluator environment](DETACHED-SCORE.md). From the RILLE checkout, give the tool the Atlas archive and a new output directory. To reproduce the complete plant transport ZIP, also supply the original `route.json` from the [controlled Paper 3 inputs](https://app.notion.com/43026b72ec87808c8d20e0a7e5a79b63). The route is the launch and planning configuration used by the plant.

```powershell
& $scorer -I -B benchmarks/scitech-paper3/rebuild_route_mesh.py `
  --atlas-zip 'D:\review\atlas039-frozen-01.zip' `
  --route-json 'D:\review\paper3-route\route.json' `
  --output 'D:\review\rebuilt-route'
```

For an installed source tree, replace `--atlas-zip` with `--atlas-root 'D:\review\atlas039'`. Omit `--route-json` when you only need the NPZ mesh. With the original route present, the output `SciTech-Paper3-v18-plant-route-and-mesh.private.zip` matches the submitted transport and can be used with the [closed-loop procedure](CLOSED-LOOP.md). Use the [public orbital rebuild](REBUILD-ORBITAL.md) for the separate orbital input files.

The [route receipt](route-mesh-rebuild-validation.json) records exact agreement from the installed tile files and a ZIP of the selected members. The native-resolution crop contains measured, native-grid fill, and coarse-fill cells according to the frozen Atlas provenance codes. These source labels describe the inherited reconstruction. The 0.2 m output interval describes sampling for the kinematic experiment.
