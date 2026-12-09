# Rerun the frozen short-route decisions

This workflow makes fresh CPU kinematic rollouts for the six Table 9 short-route assignments. It restores the three frozen heads and runs the submitted full, perception-masked and fixed physical decision comparison at each delivered observation. The full arm executes; the paired arms are evaluated on the same decision state. The original report reused paths where those commands agreed.

## Restore the actor role

Use the [pinned Windows receiver](WINDOWS-RECEIVER.md) and a fresh [closed-loop source stage](CLOSED-LOOP.md), stopping after `prepare`. Obtain the controlled short actor ZIP from the project custodian. The [code-only source kit](paper3-v18-short-inference-source.zip) includes the original actor, learned-head definition and relocation wrappers.

| Controlled input | SHA-256 |
| --- | --- |
| `SciTech-Paper3-v18-short-route-actor-only.private.zip`, 11 entries including the exact three terminal checkpoints and frozen run records | `1ef97b67920842689af339d5aed18f1a8a46786d209b9b4f80bae9ebfb3169cc` |
| `SciTech-Paper3-v18-short-native-evaluator-only.private.zip`, archived comparison and owner journals for the detached evaluator | `51b13c62f2fdb09bc470bc248b22be0d17fee039b14dcad648cb5e973e060870` |

```powershell
$source = 'D:\review\short-inference-source'
$intake = 'D:\review\short-actor-inputs'
$fresh = 'D:\review\short-fresh'
Expand-Archive -LiteralPath 'benchmarks/scitech-paper3/paper3-v18-short-inference-source.zip' -DestinationPath $source
& $receiverPython -I -B "$source/prepare_short_actor.py" `
  --archive 'D:\review\actor-downloads\SciTech-Paper3-v18-short-route-actor-only.private.zip' `
  --output $intake
New-Item -ItemType Directory -Path $fresh | Out-Null
$env:CUDA_VISIBLE_DEVICES = '-1'
$env:OPENBLAS_NUM_THREADS = '1'
$env:OMP_NUM_THREADS = '1'
foreach ($seed in 44100, 44101, 44102) {
  & $receiverPython -I -B "$source/replay_short_route.py" `
    --stage 'D:\review\v18-closed-loop-stage' --original $intake --seed $seed `
    --output "$fresh/short-$seed-actor" --media "$fresh/short-$seed-media" `
    --journal "$fresh/short-$seed-owner.private.jsonl"
  if ($LASTEXITCODE -ne 0) { throw "Frozen short route failed for seed $seed" }
}
```

The renderer runs in a separate process and writes the private pose journal outside both actor output directories. The actor rejects reads of the terrain and the detached journal, and receives only the rendered observation stream. The wrappers relocate pinned paths and route the journal. The policy, dynamics, renderer and scoring algorithms retain their original source.

## Compare after the actors exit

Use the [detached-score environment](DETACHED-SCORE.md):

```powershell
& $scorer -I -B "$source/score_short_rollouts.py" `
  --archive 'D:\review\evaluator\SciTech-Paper3-v18-short-native-evaluator-only.private.zip' `
  --recordings $fresh --output 'D:\review\evaluator\short-fresh-score'
```

The Windows receiver used CPython 3.11.9, Torch 2.7.0+cu128 on CPU, NumPy 1.26.0, and Warp 1.8.1. The original Linux run used the bundled Warp 1.8.2 package. Both short routes are development cases at one site.

The verified Windows CPU rerun matched all 78 decision records, physical commands, packet IDs, priors and feature flags across three seeds. The six endpoint scores remained 4.248–4.283 m. The largest absolute path or endpoint change was 3.56 × 10⁻¹⁵ m. The diagnostic probability shift differed by up to 1.04 × 10⁻⁵, and measured processing charges increased by 2.08–2.40 s per assignment. The [clean-package receipt](short-inference-validation.json) records the full-precision summary. The verifier uses cross-platform thresholds of 10⁻¹⁰ m for pose and endpoint changes and 10⁻⁴ for the probability-shift delta. The [archived-score workflow](SHORT-NATIVE-CONTROLS.md) is the byte-exact path for the original files.
