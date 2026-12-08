# Run RILLE

Choose the terrain and physics you need. The [v0.1.0rc1 release](https://github.com/leoask2002/RILLE/releases/tag/v0.1.0rc1) contains the authored portable example, a separate public S1 terrain package and the MIT native receiver source.

For RILLE 2, use the [Chang’e‑6 Windows reproduction guide](ce6-reproduction.md). It covers the CC BY 4.0 patch, the portable rover and camera, and the complete author-grid rebuild from upstream data.

| Workload | Download | Tested setup and output |
| --- | --- | --- |
| Portable dynamics | [RILLE v0.1.0rc1 source ZIP](https://github.com/leoask2002/RILLE/archive/refs/tags/v0.1.0rc1.zip) or the same tag via Git | Windows or Ubuntu with x86-64 CPython 3.12. Drive across a seam, brake, and save a trajectory and IMU samples. |
| Chang’e‑4 S1 scene | [CC BY 4.0 terrain ZIP](https://github.com/leoask2002/RILLE/releases/download/v0.1.0rc1/RILLE-CE4-S1-terrain-cc-by-4.0.zip) | Inspect the mesh, elevation grid and provisional texture support. [Scene figure and attribution](gallery.md#change-4-s1-terrain). |
| Native Atlas-039 tile sample | Public archive pending redistribution clearance | Verified on Windows 11 RTX and Ubuntu 22.04.5 RTX. The pinned tile 11/14 route uses two coexisting rovers with calibrated sensors. |
| Full native Atlas-039 | Public archive pending redistribution clearance | Verified on Windows 11 RTX and Ubuntu 22.04.5 RTX with all 441 baked tiles installed. The smoke drives the same tile 11/14 route. |

## Portable dynamics

Extract the ZIP or clone the repository. Use the command for your shell from the RILLE directory. The first installation needs access to Python package downloads or an existing package cache.

```powershell
py -3.12 scripts/first_run.py
```

```bash
python3.12 scripts/first_run.py
```

If Python is installed without the Windows launcher, use its full Python 3.12 executable path. If a previous attempt created the output directory, supply `--output out/first-drive-02`. Add `--installer pip` to choose pip explicitly.

The console prints `RILLE FIRST DRIVE PASS` after movement, contact, braking, and finite timestamped IMU samples pass. Open `first-run.json` for the selected backend and receipt digest. Open `drive.json` for details and `guest-rover.json` to start [adapting your own rover](terrain-and-rovers.md#bring-your-rover). This example reports IMU samples at settle and stop. Use the [stereo and CUDA guide](../benchmarks/REPRODUCE.md) for camera frames and GPU workloads.

## Verified release checks

The RC1 source tag pins commit `2ae1dc56487498274a524b86ab2f467082ff79bb`. Fresh public clones used CPython 3.12, MuJoCo 3.3.7 and new dependency environments. Each drive crossed the seam and braked within the 0.025 m/s threshold. Both first-drive JSON receipts reported scene manifest SHA‑256 `675a5177dd9d2c2d9e34d8e4223ea1364e83e638b44bb7d6f74af52819690e5c`.

| Host | Command after cloning | Observed stop speed |
| --- | --- | ---: |
| Windows 11, short checkout path | `py -3.12 scripts/first_run.py --installer pip --output out/first-drive` | 0.01858 m/s · [Receipt](evidence/rc1-first-drive-windows.json) |
| Ubuntu 22.04.5, with uv installed | `python3.12 scripts/first_run.py --installer uv --output out/first-drive` | 0.02183 m/s · [Receipt](evidence/rc1-first-drive-ubuntu.json) |

Compare a repeat using the numerical gates in the receipt. Drive digests can differ across platforms. The five attached release assets were verified against their SHA‑256 after anonymous download. [Release downloads and checksums](https://github.com/leoask2002/RILLE/releases/tag/v0.1.0rc1).

## Native Atlas-039

The tile sample and full atlas require Atlas assets, the native receiver source, an RTX GPU, and a local installation of Isaac Sim 5.1. Run NVIDIA's compatibility checker before bringing up the scene. Use the reproduction guide to select the launcher for your platform and check the input hashes. [Native receiver source](../downloads/RILLE-Atlas039-RC3-native-receiver.zip) · [Atlas-039 reproduction guide](atlas039-reproduction.md) · [Isaac Sim installation guide](https://docs.isaacsim.omniverse.nvidia.com/5.1.0/installation/install_workstation.html)

The full map is intended to launch from prebuilt terrain. The optional terrain reconstruction workflow uses its own inputs and is documented separately.
