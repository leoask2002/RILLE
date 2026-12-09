# Re-score the short-route and native shadow controls

This workflow reproduces the two remaining Table 9 scorecards from their archived observations and decisions. It verifies the original short-route checkpoints on CPU and reruns the detached scoring for three seeds. It separately recomputes the native shadow scores using the exact original pose journals and forecast queue.

## Inputs

Extract the [public source kit](paper3-v18-short-native-source.zip). Obtain the two controlled intake archives through the approved submission channel and keep them in the detached evaluation workspace.

| Controlled archive | Contents | SHA-256 |
| --- | --- | --- |
| `SciTech-Paper3-v18-short-native-evaluator-only.private.zip` | Short-route decision traces and matching owner journals, and the native forecast, audit and two original drive-journal members. | `51b13c62f2fdb09bc470bc248b22be0d17fee039b14dcad648cb5e973e060870` |
| `SciTech-Paper3-v18-short-checkpoint-custody.private.zip` | Three closed training receipts, 96 version receipts and nine checkpoint and training-buffer pairs. | `dd69e2cbc1b54fa376e0583ab83c0d6278cf147798735fa5f682b02696d4eb71` |

The source kit contains the original detached scorers and the exact input and output hashes. The native re-score uses the unmodified math and a replacement reader for the two journal members, whose bytes were independently checked against the original 2.44 GB capture archives. The original scorer was also run directly against those archives.

## Short-route development control

Use the [Windows proposal receiver environment](WINDOWS-RECEIVER.md) and one fresh output directory:

```powershell
$src = 'D:\review\short-native-source'
Expand-Archive -LiteralPath benchmarks/scitech-paper3/paper3-v18-short-native-source.zip -DestinationPath $src
$inputs = 'D:\review\evaluator\SciTech-Paper3-v18-short-native-evaluator-only.private.zip'
$env:CUDA_VISIBLE_DEVICES = '-1'
$env:OPENBLAS_NUM_THREADS = '1'
& $receiverPython -I -B "$src/verify_local_controls.py" short `
  --evaluator $inputs `
  --checkpoints 'D:\review\evaluator\SciTech-Paper3-v18-short-checkpoint-custody.private.zip' `
  --output 'D:\review\evaluator\short-route-rescore'
```

The three full scores and three validated masked-equivalence scores match their original bytes. The final scorecard restores nine checkpoints and reproduces the original six arrivals at 4.25–4.28 m endpoint error. It verifies 78 delivered CNN-B decisions and zero changed commands in either the masked or fixed-pursuit comparison. The masked and disabled scores reuse equivalent command traces under the registered reset and noise contract. This is a short-route development comparison, with no new training or driving.

## Native shadow control

Use the [detached-score environment](DETACHED-SCORE.md) with CPython 3.12.14 and NumPy 2.2.6:

```powershell
& $scorer -I -B "$src/verify_local_controls.py" native `
  --evaluator $inputs --output 'D:\review\evaluator\native-shadow-rescore'
```

The original scorecard matches across 5,040 motion deliveries and 504 scheduled camera opportunities. There were 492 supported camera windows. Frozen CNN-B was within 5 m in 492 of them, deterministic B in 148, and the delivered prior in all 492. The recorded shadow proposals issued zero position updates. The native result applies to two short restored development paths. It verifies the archived forecast scoring and queue, with no new forecasts, render or physical run.
