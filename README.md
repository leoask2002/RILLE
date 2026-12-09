# RILLE · Reproducible Illumination and Locomotion in Lunar Environments

[![Two RILLE rovers, their stereo camera masts and wheel shadows seen against the low ridges of the Chang’e‑4 S1 terrain](media/showcase/s1-surface-portrait.jpg)](docs/gallery.md#surface-portrait)

*Two parked RILLE rovers on the public Chang’e‑4 S1 elevation mesh. Low sunlight reveals the relief behind the far rover and the tread shadows beneath the near one.* [Watch the five-second flyby](docs/gallery.md#change-4-rover-flyby) · [Recreate this view and credit the terrain](docs/gallery.md#surface-portrait)

Drive across a tile seam, replay what the rover saw, or change the Sun and watch the shadows move. Start with the included CPU drive on Windows or Ubuntu. The same project also provides CUDA batch experiments and an Isaac Sim workflow for reconstructed Chang’e‑4 terrain.

[**Run your first drive**](#quickstart) · [**Explore the gallery**](docs/gallery.md) · [**Read the paper**](https://arxiv.org/abs/2612.01146v1) · [**Download the release**](https://github.com/leoask2002/RILLE/releases/tag/v0.1.0rc1)

For the SciTech paper on long-horizon lunar navigation, start with the [reviewer reproduction guide](benchmarks/scitech-paper3/README.md) or [download the verified source ZIP](https://codeload.github.com/leoask2002/RILLE/zip/d37c87bf715e55d8f99904085a414e01ae958b41). The guide links the submitted result checks and exact Atlas-039 input requirements.

## Quickstart

| Environment | Release and start guide |
| --- | --- |
| RILLE 1 · Chang’e‑4 | [v0.1.0rc1 downloads](https://github.com/leoask2002/RILLE/releases/tag/v0.1.0rc1) · [S1 terrain, authored drive and native receiver](docs/start-here.md) |
| RILLE 2 · Chang’e‑6 | [Windows reproduction guide](docs/ce6-reproduction.md) · [Versioned releases](https://github.com/leoask2002/RILLE/releases) |

The Chang’e‑6 release runs a rover and regenerates camera products on a measured, CC BY 4.0 terrain patch. It also rebuilds the complete mission DEM and DOM grids from the original publisher downloads.

Use x86‑64 CPython 3.12 on Ubuntu or Windows. The first drive uses CPU physics with the included terrain and rover. Start in a short directory path on Windows.

<details open>
<summary><strong>Ubuntu</strong></summary>

```bash
git clone --branch v0.1.0rc1 --depth 1 https://github.com/leoask2002/RILLE.git rille-rc1
cd rille-rc1
python3.12 scripts/first_run.py
```

</details>

<details>
<summary><strong>Windows PowerShell</strong></summary>

```powershell
git clone --branch v0.1.0rc1 --depth 1 https://github.com/leoask2002/RILLE.git rille-rc1
Set-Location rille-rc1
py -3.12 scripts/first_run.py --installer pip
```

</details>

Look for `RILLE FIRST DRIVE PASS`. Open `out/first-drive/first-run.json` for the backend and timestamped IMU checks, and `out/first-drive/drive.json` for motion, wheel contact, seam crossing, and braking. The installer creates an isolated environment. Use a fresh `--output` path for another run. Fresh public tag installs passed on Windows 11 and Ubuntu 22.04.5. [Recorded checks and exact commands](docs/start-here.md#verified-release-checks)

## Choose an experiment

| What you can run | Where to start | Runtime |
| --- | --- | --- |
| Drive a stock rover or bring your own wheeled robot | [Rover profiles, sensor mounts, and migration](docs/terrain-and-rovers.md#bring-your-rover) | MuJoCo CPU |
| Change camera, Sun, or terrain and regenerate RGB, optical depth, and visibility | [Static scene and replay](docs/setup.md#install-from-a-clean-clone) · [CPU/CUDA checks](docs/setup.md#confirm-cpu-or-cuda-execution) | Python or Warp |
| Generate stereo pairs and check sensor delivery | [Stereo smoke and pinned benchmark](benchmarks/REPRODUCE.md) | CPU physics, optional CUDA rays |
| Export a scene, build a harness, or scale rollouts | [OpenUSD setup](docs/setup.md#choose-a-workload) · [Python API](docs/python-api.md) · [Benchmark recipe](benchmarks/REPRODUCE.md) | Backend-specific |

[![Direct light, solar visibility, and valid terrain hits from the same public camera case](docs/media/authored-scene.png)](docs/gallery.md#camera-evidence)

*One authored camera case with matching direct-light RGB, solar visibility, and terrain-hit masks. [Generate and replay the case](docs/setup.md#install-from-a-clean-clone).*

## Measured performance

One RTX 5090 Laptop GPU advanced **4,096 independent rover worlds at 20 Hz** on the paper’s state-only workload. At that batch size, CUDA delivered 3.15 times the throughput of the matched 24-worker CPU run. The 50 ms deadline in the latency panel shows which batches sustained the control rate. [Reproduce the benchmark](benchmarks/REPRODUCE.md)

[![Paper figure comparing host throughput and P95 control latency as the number of independent rover worlds increases](media/qualified-scaling.png)](docs/gallery.md#measured-paper-figures)

| Authored physics workload | Stock CPU | Qualified CUDA |
| --- | ---: | ---: |
| 256 worlds, host transitions/s | 27,534 | 7,049 |
| 4,096 worlds, host transitions/s | 30,045 | 94,538 |
| 4,096 worlds, batch latency P95 | 158.95 ms | 49.14 ms |
| 12,288 worlds, sustained peak transitions/s | — | 117,627 |

The timed job delivers the same packed position and velocity fields to the host at 20 Hz control, with 400 Hz physics, rigid contact, and one authored rover per independent world. At 4,096 worlds the repaired CUDA route measured **9.30 mm worst-world trajectory P95 difference** against stock CPU and passed braking and independent reset. The 4,352-world batch passed the physics checks at 57.05 ms P95. The 17,920-world batch was the largest qualified at 194.59 ms P95, and the Windows host commit guard stopped 18,432. [Data and hardware](benchmarks/README.md) · [Fixed paper snapshot](https://github.com/leoask2002/RILLE/tree/dee1724084bebaa57b39bf7c33625b955ab5e867/benchmarks)

The paper records both the contact discrepancy that motivated the repair and the route, braking, and independent-reset checks that follow it. [Contact and qualification results](https://arxiv.org/html/2612.01146v1#S4).

| Separate sensor and rendering workloads | Measured comparison |
| --- | --- |
| 160 worlds, 96 × 60 per eye, 5 Hz stereo with CPU dynamics | CUDA ray generation raised delivery from 1,641 to 2,297 valid stereo pairs/s versus uploading full ray bundles. |
| Two authored 192 × 120 direct-light views per batch | Warp delivered 28.41 images/s on CPU and 1,306.51 on CUDA with synchronization and readback. |

Each row uses its own output and timing boundary. Native Isaac RTX driving, absolute localization, and third-party simulator performance require separate measurements. [Sensor protocol and results](https://arxiv.org/html/2612.01146v1#S4.SS3)

## Chang’e‑4 terrain and native workflows

[![Released Chang’e-4 S1 elevations and provisional orthomosaic coverage in local east and north coordinates](media/ce4-s1-terrain.png)](docs/gallery.md#change-4-s1-terrain)

*The public S1 scene pairs a cropped Yue Zongyu DEM with a cropped and translated orthomosaic from Yueyang Li, Wenzhe Fa, and Bojun Jia. The empty regions on the right show where the texture has no support. [Rebuild this figure and credit the data](docs/gallery.md#change-4-s1-terrain).*

| Artifact | Availability and scope |
| --- | --- |
| Authored scene, configurable rovers, and benchmark fixture | Included with the public source. The CPU drive and benchmark smoke use this terrain. |
| Chang’e‑4 S1 terrain and MIT native receiver source | [Versioned public downloads with SHA‑256 checksums](https://github.com/leoask2002/RILLE/releases/tag/v0.1.0rc1). S1 is a separate CC BY 4.0 scene. |
| Full Atlas‑039 RC3 | Controlled data access pending redistribution coverage for the exact payload. [Manifest verification and Isaac Sim launch](docs/atlas039-reproduction.md). |

Atlas‑039 has **441 tiles, 7,056 windows and 840 audited shared edges**. Its **5 cm grid spacing** describes the bake. Independent 5 cm physical qualification covers zero atlas cells. [Terrain validation](docs/terrain.md) · [Native and flight evidence](https://arxiv.org/html/2612.01146v1#S5)

The published native evidence includes 1,328 control windows per rover from a 66.4 s shared-scene drive. The local shadow analysis found a gain in agreement under one Sun and a regression under the other. [Native and shadow results](docs/gallery.md#measured-paper-figures).

## Reproduce and cite

- Record the source commit or release tag, scene manifest digest, backend lock, device, full command and result receipt. Use the [reproducibility issue template](.github/ISSUE_TEMPLATE/reproducibility.md) to share a run.
- Use the [experiment guide](docs/experiments.md) to hold the route, camera, frame, timing, and output contract fixed when comparing methods. Retain failures and numerical tolerances alongside performance measurements.
- Cite the [software](CITATION.cff) and [preprint](https://arxiv.org/abs/2612.01146v1). See the [MIT license](LICENSE) and [third-party notices](THIRD_PARTY_NOTICES.md) for the solver patch and terrain credits. [Contribute](CONTRIBUTING.md).
