# Run RILLE

Choose the terrain and physics you need. The portable package includes an authored two-tile scene. The native packages use the exact Atlas-039 assets and NVIDIA Isaac Sim.

| Workload | Download | Tested setup and output |
| --- | --- | --- |
| Portable dynamics | [RILLE source ZIP](https://github.com/leoask2002/RILLE/archive/refs/heads/main.zip) or a tagged commit | Windows or Ubuntu with x86-64 CPython 3.12. Drive across a seam, brake, and save a trajectory and IMU samples. |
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

## Native Atlas-039

The tile sample and full atlas require Atlas assets, the native receiver source, an RTX GPU, and a local installation of Isaac Sim 5.1. Run NVIDIA's compatibility checker before bringing up the scene. Use the reproduction guide to select the launcher for your platform and check the input hashes. [Native receiver source](../downloads/RILLE-Atlas039-RC3-native-receiver.zip) · [Atlas-039 reproduction guide](atlas039-reproduction.md) · [Isaac Sim installation guide](https://docs.isaacsim.omniverse.nvidia.com/5.1.0/installation/install_workstation.html)

The full map is intended to launch from prebuilt terrain. The optional terrain reconstruction workflow uses its own inputs and is documented separately.
