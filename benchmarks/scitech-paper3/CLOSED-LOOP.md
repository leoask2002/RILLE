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

If the custodian supplied a single actor custody ZIP, [restore it first](REVIEWER-INTAKE.md#verify-a-clean-intake) into a fresh directory and use that directory for `--downloads`. The fresh renderer starts from the pinned plant and frozen weights.

```powershell
$tool = (Resolve-Path benchmarks/scitech-paper3/run_closed_loop.py).Path
$drivePython = (Resolve-Path .paper3-receiver-venv/Scripts/python.exe).Path
$stage = 'D:\review\v18-stage'
& $drivePython -I -B $tool prepare --stage $stage `
  --receiver 'benchmarks/scitech-paper3/paper3-v18-proposal-source.zip' `
  --downloads 'D:\review\authorized-downloads'
```

## Launch on the guarded GPU

Use the separate guarded environment below and a new run output directory on the same drive as the stage. Select `demo` for one run or `cohort` for the eight offset and four centered runs. The cohort uses no more than two simultaneous worlds. The Windows launcher reserves the existing slot file for GPU 0 before preflight and releases it when the guarded process exits. On a shared machine, use the same slot file as the other workloads. On a dedicated reviewer machine, create a local slot file once and use that path for all runs.

```powershell
py -3.12 -m venv .paper3-gpu-guard-venv
$guardPython = (Resolve-Path .paper3-gpu-guard-venv/Scripts/python.exe).Path
& $guardPython -I -m pip --isolated install --only-binary=:all: --require-hashes `
  --index-url https://pypi.org/simple `
  --requirement benchmarks/scitech-paper3/windows-cp312-cuda-guard-requirements.txt

$SharedGpuSlot = 'D:\review\gpu0.slot'
# Dedicated machine only, if the agreed slot file does not already exist.
# New-Item -ItemType File -Path $SharedGpuSlot
$arm = 'demo'
& .\benchmarks\scitech-paper3\run_closed_loop_guarded.ps1 -Stage $stage -Arm $arm `
    -DrivePython $drivePython -GuardPython $guardPython -SharedGpuSlot $SharedGpuSlot `
    -RunOutput 'D:\review\v18-demo-receipts'
if ($LASTEXITCODE -ne 0) { throw 'Check the lease refusal, preflight, or owner receipt before scoring.' }
```

The output directory contains `preflight.jsonl` and, after admission, `owner/owner.json`, `owner/run.log` and `owner/resources.jsonl`. A busy slot writes `lease-refusal.txt` before any renderer starts.

## Score after the camera and controller stop

Use the [Windows evaluator environment](DETACHED-SCORE.md). Run the scorer in a new evaluator-only directory after render completion. It copies the freshly sealed actor outputs and freshly generated evaluator journals there, and compares them against public digests of the submitted experiment. The scorer never feeds truth back to the controller.

```powershell
& $scorer -I -B $tool evaluate --stage $stage --arm $arm `
  --score-kit 'benchmarks/scitech-paper3/paper3-v18-score-source.zip' `
  --evaluator 'D:\review\v18-detached-score'
```

The verifier checks the original plan, packet metadata and sensor hashes, motion commands, proposal and prior values, detached scores, and figure inputs. The original scorer also rehashes stored sensor bytes. Execution-time fields differ among runs. The verifier accounts for the full charged-duration difference using the measured inference charge, with acquisition and delivery timestamps kept exact. A terminal `closed-loop-verification.json` requires every assigned run to pass.

The [relocated campaign receipt](closed-loop-validation.json) records the 13 fresh matches and the separate check of the published launcher with the compact rig record.

The [guarded launcher receipt](guarded-launch-validation.json) records a clean Windows demonstration that reproduced 211 packets and 20 proposal rows and passed the detached score check. A deliberately held slot was refused before preflight. The historical 12-run cohort comparison is in the separate campaign receipt.

The [released cohort receipt](public-cohort-validation.json) verifies all eight offset drives and four centered controls from a signed-out source download and a fresh restore of the actor custody ZIP. The guarded render and detached score matched all 3,355 cohort packets and 474 paired proposal rows. The two guarded launcher receipts together cover the full 13-drive roster and 3,566 packets. Reviewer authorization for the original actor custody ZIP is still required.
