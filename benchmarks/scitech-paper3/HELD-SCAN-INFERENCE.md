# Rerun the Apollo held scan policy

This workflow re-encodes the 32 frozen stereo observation contexts, binds the archived timed stereo and LiDAR cues, and reruns all four scan selectors and the frozen turn decoder. The Windows CPU receiver uses the original encoder weights, original policy configuration, and recorded stationary observations at eight Apollo west forks. The detached evaluator scores movement on the original checked geometry.

## Run the actor

Use the [Windows receiver environment](WINDOWS-RECEIVER.md). Obtain the controlled actor-only intake from the project custodian. The [source ZIP](paper3-v18-held-scan-inference-source.zip) contains the authored programs and the frozen encoder definition. The actor intake contains 11 files, including the original weights, capture shards, time bindings and policy configuration.

```powershell
$source = 'D:\review\held-scan-source'
$intake = 'D:\review\held-scan-intake'
$archive = 'D:\review\actor-downloads\SciTech-Paper3-v18-held-scan-actor-only.private.zip'
if ((Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash -ne '03258be6ff3a6441dc507e82f0d962430a4c0eaf7e20cd469e31754982b67980') {
    throw 'Wrong frozen held-scan actor intake'
}
Expand-Archive -LiteralPath 'benchmarks/scitech-paper3/paper3-v18-held-scan-inference-source.zip' -DestinationPath $source
Expand-Archive -LiteralPath $archive -DestinationPath $intake
Copy-Item -LiteralPath "$source/encoder/model.py" -Destination "$intake/encoder/model.py"
$env:CUDA_VISIBLE_DEVICES = '-1'
$env:OPENBLAS_NUM_THREADS = '1'
$env:OMP_NUM_THREADS = '1'
$tape = 'D:\review\held-scan-fresh.private.json'
& $receiverPython -I -B "$source/replay_scan.py" --source $source --inputs $intake `
  --trainer $source --packer $source --encoder "$intake/encoder" --output $tape
if ($LASTEXITCODE -ne 0) { throw 'Held-scan inference failed' }
```

The actor subprocess receives the frozen decoder and timed observations over standard input. The broker withholds each paid observation from the actor until it commits to the scan and advances to its delivery clock. Give the evaluator archive only to the detached scoring process.

## Score the regenerated actor tape

Use the [detached-score environment](DETACHED-SCORE.md) and [original evaluator archive](HELD-CONTROLS.md). Start with a fresh evaluator output directory.

```powershell
& $scorer -E -s -B benchmarks/scitech-paper3/verify_held_controls.py `
  --archive 'D:\review\evaluator\SciTech-Paper3-v18-held-controls-evaluator-only.private.zip' `
  --fresh-actor-tape $tape --output 'D:\review\evaluator\fresh-held-scan'
```

All 1,536 votes and turn commands were regenerated from the pinned inputs. The resulting per-attempt CSV, aggregate CSV and paired-control JSON matched the frozen outputs byte for byte. A repeat from a clean package extraction also reproduced the new actor tape exactly. The detached evaluator refused an intentionally changed command before writing a scan scorecard. [Verification receipt](held-scan-inference-validation.json).

Fixed uncertainty reached 320/384 goals with 192 scans. Always-scan reached the same 320 goals with 384 scans, and never-scan reached 288/384 goals. The experiment uses saved stationary observations at eight forks in one held block and a geometric 200 m approach. Use the [dedicated regional replay](HELD-REGIONAL-INFERENCE.md) to regenerate the 216 separate scheduled-scan responses before scoring them. The new run verifies the scan-policy decisions and scores on Windows using subprocess message separation. The original Linux isolation attestation remains separate.
