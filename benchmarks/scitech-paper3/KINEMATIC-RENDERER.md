# Reproduce the kinematic renderer startup

The [source archive](paper3-v18-kinematic-renderer-source.zip) contains the 17 frozen Python source files reached by the V18 renderer, their hashes, a smoke launcher, and the MIT license. The 200 m study used this kinematic stereo and LiDAR renderer. The [native Isaac/PhysX receiver](../../docs/atlas039-reproduction.md) serves a separate workload.

Obtain `SciTech-Paper3-v18-plant-route-and-mesh.private.zip` through the [controlled project handoff](https://app.notion.com/43026b72ec87808c8d20e0a7e5a79b63). It contains the exact processed mesh and route for this test. Keep the inputs and emitted packets in a renderer-only workspace. The launcher verifies the original source hashes and both input hashes before rendering. The full Atlas, learned actor, and evaluator archives are separate.

From a RILLE checkout on 64-bit Windows with CPython 3.11.9, install the four hash-pinned public wheels in a new virtual environment:

```powershell
py -3.11 -c "import platform; assert platform.python_version() == '3.11.9'"
py -3.11 -m venv .paper3-renderer-venv
$renderPython = (Resolve-Path .paper3-renderer-venv/Scripts/python.exe).Path
& $renderPython -I -m pip --isolated install --only-binary=:all: --require-hashes `
    --index-url https://pypi.org/simple `
    --requirement benchmarks/scitech-paper3/windows-cp311-renderer-requirements.txt
```

```powershell
$source = 'benchmarks/scitech-paper3/paper3-v18-kinematic-renderer-source.zip'
$plant = 'D:\review\SciTech-Paper3-v18-plant-route-and-mesh.private.zip'
if ((Get-FileHash -LiteralPath $source).Hash -ne '6789355D788447331B1024437A460E46D511AE049090BCFCDCE96A2D431E2056') { throw 'Source hash mismatch' }
if ((Get-FileHash -LiteralPath $plant).Hash -ne 'FBCF6B4497874F9E2AFF399FBD68F945F3BA33A49C0B2CAA2E3DBC4E55A4C1BA') { throw 'Input hash mismatch' }
Expand-Archive -LiteralPath $source -DestinationPath 'D:\review\paper3-renderer-source'
Expand-Archive -LiteralPath $plant -DestinationPath 'D:\review\paper3-plant-inputs'
& $renderPython -I -B 'D:\review\paper3-renderer-source\run_renderer_smoke.py' `
    --inputs 'D:\review\paper3-plant-inputs' --output 'D:\review\paper3-renderer-cpu' --backend cpu
```

For CUDA select `--backend cuda`, use a fresh output path, and run under the project's GPU preflight, exclusive slot and resource supervisor. The [startup receipt](kinematic-renderer-validation.json) records two byte-identical packets per backend between the original layout and the relocated renderer. The relocated CUDA reset also matched the submitted reset. Each comparison included the sensor bytes, calibration and packet metadata, with measured wall-clock processing time excluded. The smoke command is a reset followed by a 0.5 m forward request.

The [full 13-drive rerun receipt](fresh-render-validation.json) records the separate closed-loop experiment. To verify the endpoints from sealed archives, follow the [detached scoring guide](DETACHED-SCORE.md).
