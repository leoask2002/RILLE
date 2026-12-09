# Exact Windows proposal replay

Use 64-bit CPython 3.11.9 on Windows. The pinned 28 wheels come from PyPI and the official PyTorch CUDA 12.8 wheel index. Their downloads total about 3.58 GB and require extra space for installation and the restored inputs. The pinned Torch wheel also runs the CPU model used in this experiment. The receiver disables CUDA for proposal inference.

From the RILLE checkout, create an isolated environment and install the hash-pinned wheels:

```powershell
py -3.11 -c "import platform; assert platform.python_version() == '3.11.9'"
py -3.11 -m venv .paper3-receiver-venv
$receiverPython = (Resolve-Path .paper3-receiver-venv/Scripts/python.exe).Path
& $receiverPython -I -m pip --isolated install --only-binary=:all: --require-hashes `
    --index-url https://pypi.org/simple --extra-index-url https://download.pytorch.org/whl/cu128 `
    --requirement benchmarks/scitech-paper3/windows-cp311-receiver-requirements.txt
& $receiverPython -I -m pip --isolated check
```

Extract the [public proposal receiver source](paper3-v18-proposal-source.zip). Keep the original filenames for the authorized [Paper 3 input packs](https://app.notion.com/43026b72ec87808c8d20e0a7e5a79b63). Those packs include the frozen model, processed map, and demonstration, offset and centered observation queries. Reviewers obtain them through the approved access route for the submission. The actor runs against the observation packs. The custodian runs detached scoring separately.

The [orbital rebuild](REBUILD-ORBITAL.md) supplies the exact orbital-intensity ZIP and February DEM volumes directly from public LROC products.

From the extracted receiver folder, run a demonstration first:

```powershell
& $receiverPython -E -s -B run_handoff.py 'C:\path\to\authorized-downloads' 'C:\path\to\new-demo-output' `
    --runtime $receiverPython --attempt launch-002
```

With all three observation packs present, omit `--attempt` and choose a fresh output folder to verify all 494 paired queries. Compare `results/verification.json` with the receiver's `expected-prediction-digests.json`. The digests cover packet IDs, both proposal coordinates, stereo-support flags and depth-pixel counts. Measured inference timings are preserved in the runtime stream and excluded from the canonical digest.

Use the [fresh CUDA rendering receipt](fresh-render-validation.json) for the separate simulation and detached-scoring check. Use the [evidence index](EVIDENCE.md) for the scope of each published artifact.
