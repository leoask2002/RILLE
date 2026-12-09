# Rerun the northern Apollo regional held control

Re-encode the original stationary captures at nine northern Apollo forks using the frozen optical encoder. The six regional modes each receive 18 observations and two goal nominations per observation. Every attempt has one scheduled scan. The separate [west-block scan policy](HELD-SCAN-INFERENCE.md) tests whether to scan.

## Run the regional actor

Use the [Windows receiver](WINDOWS-RECEIVER.md) and the two public source archives, [regional actor](paper3-v18-held-regional-inference-source.zip) and [shared encoder and feature source](paper3-v18-held-scan-inference-source.zip). Obtain the controlled actor-only intake from the data custodian. It includes the original regional observation shards, selection, decoder and encoder weights. The two held studies have different actor intakes.

```powershell
$source = 'D:\review\regional-source'
$shared = 'D:\review\held-scan-source'
$intake = 'D:\review\regional-intake'
$archive = 'D:\review\actor-downloads\SciTech-Paper3-v18-held-regional-actor-only.private.zip'
$tapes = 'D:\review\regional-fresh-tapes'
if ((Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash -ne 'f6970912dc5577eb5e15e05c7fd17d3e1cb20699d3def7edb95a26df43ae131f') {
    throw 'Wrong frozen regional actor intake'
}
Expand-Archive -LiteralPath 'benchmarks/scitech-paper3/paper3-v18-held-regional-inference-source.zip' -DestinationPath $source
Expand-Archive -LiteralPath 'benchmarks/scitech-paper3/paper3-v18-held-scan-inference-source.zip' -DestinationPath $shared
Expand-Archive -LiteralPath $archive -DestinationPath $intake
Copy-Item -LiteralPath "$shared/encoder/model.py" -Destination "$intake/encoder/model.py"
$env:CUDA_VISIBLE_DEVICES = '-1'
$env:OPENBLAS_NUM_THREADS = '1'
$env:OMP_NUM_THREADS = '1'
& $receiverPython -I -B "$source/replay_regional.py" --scan-source $shared --inputs $intake --output $tapes
if ($LASTEXITCODE -ne 0) { throw 'Regional actor replay failed' }
```

The broker computes cue differences from the original reference hypotheses and passes delivered features and clocks to the frozen actor subprocess. The original Linux namespace audit remains separate from this Windows replay.

## Score using the detached evaluator

Use the [detached environment](DETACHED-SCORE.md) and the [original evaluator-only archive](HELD-CONTROLS.md). To score the regional replay alone, omit the optional west-block tape argument. In that case the evaluator uses archived west-block responses to verify those score files.

```powershell
& $scorer -E -s -B benchmarks/scitech-paper3/verify_held_controls.py `
  --archive 'D:\review\evaluator\SciTech-Paper3-v18-held-controls-evaluator-only.private.zip' `
  --fresh-regional-tapes $tapes --fresh-actor-tape 'D:\review\held-scan-fresh.private.json' `
  --output 'D:\review\evaluator\both-fresh-held'
```

All 216 regional responses, including feature values, clocks, margins, headings and physical commands, matched the six original actor tapes byte for byte. Both regional score CSVs matched the submitted bytes. An evaluation using both newly generated held-decision sets reproduced all five frozen score artifacts. The regional comparison uses stationary capture contexts and checked geometry along a reused 200 m approach. [Verification receipt](held-regional-inference-validation.json).
