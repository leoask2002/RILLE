# Regenerate the native shadow forecasts

This workflow reruns frozen CPU inference on the archived sensor streams of the two native Table 9 paths. It reproduces the stereo and LiDAR feature hashes, raw position proposals, camera readiness and delivered priors. The native positions were evaluated in shadow with zero position updates and zero new controller commands.

## Inputs and frozen inference

Use the [Windows receiver environment](WINDOWS-RECEIVER.md) with CPython 3.11.9, NumPy 1.26.0, SciPy 1.15.3, OpenCV 4.11.0 and Torch 2.7.0+cu128. Inference runs on CPU. Download the [code-only native source kit](paper3-v18-native-inference-source.zip). Obtain the exact actor archive from the controlled project custodian.

| Controlled intake | Scope | SHA-256 |
| --- | --- | --- |
| `SciTech-Paper3-v18-native-shadow-actor-only.private.zip` | Public-to-actor native camera, LiDAR and navigation packets, the measured calibration, model and processed map inputs. 2,305 input files. | `632c7fa6a10c652f2f6b55f444d43953649737f99fcc9c869ae7a58412988131` |
| `SciTech-Paper3-v18-short-native-evaluator-only.private.zip` | Original work-timing trace, owner pose journals and audit. Separate evaluator only. | `51b13c62f2fdb09bc470bc248b22be0d17fee039b14dcad648cb5e973e060870` |

```powershell
$source = 'D:\review\native-inference-source'
Expand-Archive -LiteralPath 'benchmarks/scitech-paper3/paper3-v18-native-inference-source.zip' -DestinationPath $source
$actor = 'D:\review\native-actor'
$forecast = 'D:\review\fresh-native-forecast.json'
& $receiverPython -I -B "$source/native_inference_replay.py" prepare `
  --archive 'D:\review\actor-downloads\SciTech-Paper3-v18-native-shadow-actor-only.private.zip' `
  --output $actor
& $receiverPython -I -B "$source/native_inference_replay.py" infer `
  --actor $actor --output $forecast
```

Preparation pins the expected archive, each observation member and the relocated source. The run rechecks the seven frozen fixture controls before forecasting. A successful run matches all 504 camera opportunities and 5,040 controller priors against the original scientific digest. The digest excludes `work_ns`, the actual wall-clock processing time per computed opportunity. The actor stage excludes owner journals, and the worker rejects evaluator paths.

## Detached comparison

Use the [detached-score environment](DETACHED-SCORE.md) with CPython 3.12.14 and NumPy 2.2.6. Run this only after the actor process exits:

```powershell
& $scorer -E -s -B "$source/score_native_forecast.py" `
  --fresh $forecast `
  --evaluator 'D:\review\evaluator\SciTech-Paper3-v18-short-native-evaluator-only.private.zip' `
  --output 'D:\review\evaluator\native-inference-score'
```

The detached step scores the fresh timings as measured. It then restores only the archived per-opportunity processing durations onto the newly inferred scientific fields, reconstructs the original forecast bytes and verifies the original scorecard hash. This checks which results depend on machine load and timing. It does not generate new camera imagery or execute a new native drive. The two paths remain short restored native development routes on one geography.
