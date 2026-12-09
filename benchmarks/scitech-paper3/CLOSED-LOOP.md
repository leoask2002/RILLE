# Rerun the full closed-loop kinematic study

This workflow regenerates the 200 m study from verified renderer and controller source, the exact processed terrain and orbital inputs, and the frozen localization model. It starts with no archived sensor packets. The experiment uses kinematic motion, the shared controller, and shadow proposals with zero applied learned position updates. Use the [native Isaac/PhysX launcher](../../docs/atlas039-reproduction.md) for the separate physical rover workload.

## Restore the inputs

Use the [Windows Python 3.11.9 environment](WINDOWS-RECEIVER.md) for rendering and controller inference. Use the [public proposal receiver source](paper3-v18-proposal-source.zip) and [detached scorer source](paper3-v18-score-source.zip) included in this checkout. Use the approved submission access route to obtain these [controlled project downloads](https://app.notion.com/43026b72ec87808c8d20e0a7e5a79b63):

- The frozen-model and map-tie archives.
- The exact plant route and mesh archive.
- The three checksum lists named in [the input lock](closed-loop-source-pins.json).

Use the [public orbital rebuild](REBUILD-ORBITAL.md) to generate the orbital-intensity ZIP and both February DEM volumes directly from LROC. The generated ZIPs match the pinned transfer files.

The [route mesh rebuilder](REBUILD-ROUTE-MESH.md) can regenerate the exact plant ZIP using the first controlled Atlas volume and original route configuration.

The included controller supplement provides the submitted cohort runner and the original action menu. The restorer retains the rig values used in the study. At startup the full actor code comes from the pinned receiver and the renderer comes from the public source archive. The restorer checks every external archive and separate raw map pins. It extracts the frozen source into a new stage and generates machine-local path bindings within that stage.

```powershell
$tool = (Resolve-Path benchmarks/scitech-paper3/run_closed_loop.py).Path
$drivePython = (Resolve-Path .paper3-receiver-venv/Scripts/python.exe).Path
$stage = 'D:\review\v18-stage'
& $drivePython -I -B $tool prepare --stage $stage `
  --receiver 'benchmarks/scitech-paper3/paper3-v18-proposal-source.zip' `
  --downloads 'D:\review\authorized-downloads'
```

## Launch on the guarded GPU

Use the separate guarded environment below, the project's shared GPU slot file, and a new supervisor receipt directory. Select `demo` for one run or `cohort` for the eight offset and four centered runs. The cohort uses no more than two simultaneous worlds. Follow the existing RTX guard and exclusive-slot rules when running on a shared workstation.

```powershell
py -3.12 -m venv .paper3-gpu-guard-venv
$guardPython = (Resolve-Path .paper3-gpu-guard-venv/Scripts/python.exe).Path
& $guardPython -I -m pip --isolated install --only-binary=:all: --require-hashes `
  --index-url https://pypi.org/simple `
  --requirement benchmarks/scitech-paper3/windows-cp312-cuda-guard-requirements.txt

$env:PYTHONPATH = (Resolve-Path src).Path
$env:CUDA_VISIBLE_DEVICES = '0'
$arm = 'demo'
& $guardPython -s -B -m rille.scaling.rss_gpu_preflight 'D:\review\v18-preflight.jsonl' --seconds 60
if ($LASTEXITCODE -ne 0) { throw 'GPU preflight refused the run.' }
$lease = [IO.File]::Open($SharedGpuSlot, 'Open', 'Read', 'None')
try {
  & $guardPython -s -B -m rille.scaling.rss_rollout_guard --gpu --timeout 700 `
    --output 'D:\review\v18-run-owner' -- $drivePython -I -B $tool render --stage $stage --arm $arm
  if ($LASTEXITCODE -ne 0) { throw 'The simulator or GPU guard returned an error.' }
} finally {
  $lease.Dispose()
}
```

## Score after the camera and controller stop

Use the [Windows evaluator environment](DETACHED-SCORE.md). Run the scorer in a new evaluator-only directory after render completion. It copies the freshly sealed actor outputs and freshly generated evaluator journals there, and compares them against public digests of the submitted experiment. The scorer never feeds truth back to the controller.

```powershell
& $scorer -I -B $tool evaluate --stage $stage --arm $arm `
  --score-kit 'benchmarks/scitech-paper3/paper3-v18-score-source.zip' `
  --evaluator 'D:\review\v18-detached-score'
```

The verifier checks the original plan, packet metadata and sensor hashes, motion commands, proposal and prior values, detached scores, and figure inputs. The original scorer also rehashes stored sensor bytes. Execution-time fields differ among runs. The verifier accounts for the full charged-duration difference using the measured inference charge, with acquisition and delivery timestamps kept exact. A terminal `closed-loop-verification.json` requires every assigned run to pass.

The [relocated campaign receipt](closed-loop-validation.json) records the 13 fresh matches and the separate check of the published launcher with the compact rig record.
