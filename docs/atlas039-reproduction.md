# Reproduce the Atlas-039 RC3 scene

The [public quickstart](../README.md#quickstart) installs the authored RILLE scene and runs a rover on Ubuntu and Windows. Exact native Atlas-039 downloads are pending redistribution clearance. Project users with access can follow the current private handoff. See [Run RILLE](start-here.md) for the supported options.

| Workload | What to install | What to verify |
| --- | --- | --- |
| Portable rover dynamics and benchmark | RILLE and the pinned `drive` or `scaling` profile | Route, contact, brake and replay with the authored fixture |
| Read the frozen Atlas | Python and optionally the pinned `usd` profile | All 441 tiles and the detailed, decorated orbital and bare orbital OpenUSD stages |
| Rerun native Atlas dynamics and sensors | The pinned LODESTAR source and Isaac Sim 5.1 with bundled Warp 1.8.2 and a compatible NVIDIA RTX driver | GPU PhysX, RTX, route and contact, calibrated sensor data and timestamps |
| Regenerate Atlas-039 | The frozen Atlas plus the Atlas-038 append inputs and pinned bake source | Rebuilt geometry, parent digests, seams, coverage and stage content |

## Get and unpack the exact bundle

Put `Atlas-039-RC3-transfer-inventory.json`, `archive-receipt.json` and the seven `atlas039-frozen-*.zip` archives in one directory. Supply `--runtime-only` to install the frozen Atlas. Allow about 25 GB of free disk space for the downloads and extracted tree. For a historical rebuild, add `atlas039-append-inputs-01.zip` and omit `--runtime-only`.

Ubuntu (from the RILLE checkout):

```bash
python3.12 scripts/atlas039_bundle.py --downloads "$HOME/Downloads/atlas039" --output "$HOME/atlas039" --runtime-only
```

Windows PowerShell (from the RILLE checkout):

```powershell
py -3.12 scripts/atlas039_bundle.py --downloads "$HOME/Downloads/atlas039" --output "$HOME/atlas039" --runtime-only
```

The command checks the inventory against the release digest, checks each archive, and checks each member before installing the tree at the new output path. Omit `--output` to verify downloads without unpacking. If the handoff supplies numbered transfer volumes, keep their names and the corresponding receipt. The same command joins and verifies them.

Expect **7 archives and 4,090 files** with `--runtime-only`. The original freeze seals **4,089 payload files** and has SHA-256 `ea5ebf10d0eb274394450b0c1d3cdd2d11b03b1bb9665e3528753c7f8a2646f8`. With the rebuild archive, expect **8 archives, 6,838 files and 14,197,148,934 extracted bytes**. Add the separately checked tile sample for the native route and calibration inputs.

## Open, drive or rebuild

Keep the extraction-relative paths. The three stage entry points are under `reports/local/ce4-rock-pilot/march/atlas-039`:

- `detailed.usda` for the detailed scene
- `orbital-decorated.usda` for orbital terrain with rocks
- `orbital-bare.usdc` for the orbital surface

In OpenUSD, open the stage with `Usd.Stage.LoadNone` and load selected payloads for the neighborhood you want to inspect. This can open the full map index with a bounded resident scene. See the [USD setup](setup.md).

The private [Atlas-039 RC3 source pin and build runbook](https://github.com/leoask2002/LODESTAR/blob/2e3f8c8dcbec52f3037e3301508bc7e44a7e0100/docs/team/07-atlas039-and-rover-handoff.md) records the seed 2404, eight-worker bake from Atlas-038, locked tools and stage checks. Use an isolated checkout, preserve the specified relative asset paths and create a new output directory for the bake. The lineage from original flight imagery includes earlier reconstruction stages and separately held inputs.

For the native drive, start with the tile 11/14 sample and the project's pinned launcher for your platform. Keep the recorded rover, calibration, route, time step, lighting and camera settings when reproducing an archived measurement. Qualify collision, wheel contact, braking and sensor clocks before running a different route or chassis. Native reproduction requires the receiver’s approved NVIDIA runtime and local GPU admission. [Windows launch recipe for project users](https://github.com/leoask2002/LODESTAR/blob/0b47ad65e91d86aa6ac3c5309da9af6e9b0937fc/docs/runbooks/atlas039-workstation-reproduction.md#start-on-windows-from-github) · [Ubuntu runtime for project users](https://github.com/leoask2002/LODESTAR/blob/3100ea31275bb72e93597908e0e667b414deece2/docs/runbooks/ce4-atlas039-yoda.md)

On Ubuntu, use the Linux smoke launcher supplied with the pinned native source handoff. Set `NATIVE_SOURCE` to that source root and `ATLAS_ROOT` to the extracted tile sample or full Atlas with the sample's native route and calibration files. Supply your approved Isaac interpreter, license record, GPU lease and device indexes.

```bash
launcher="$NATIVE_SOURCE/scripts/assets/run_atlas039_linux_smoke.sh"
bash "$launcher" --verify-only "$NATIVE_SOURCE" "$ATLAS_ROOT"
bash "$launcher" "$NATIVE_SOURCE" "$ATLAS_ROOT" "$ISAAC_PYTHON" \
    "$LICENSE_RECORD" "$GPU_LEASE" "$PHYSICAL_GPU" "$KIT_GPU" atlas039-smoke-01
```

The verified Ubuntu host used 22.04.5 LTS, an RTX 6000 Ada with driver 550.90.12, Isaac Sim 5.1 and Warp 1.8.2. Both native packages completed the same two-rover smoke as Windows, with 83 control windows, four exterior frames and eight onboard eye frames per run. The full-package run verified the 4,089 frozen asset files, including all 441 baked ground tiles, and drove the screened tile 11/14 corridor.

For a custom rover, use the [portable rover geometry and calibration examples](terrain-and-rovers.md#bring-your-rover). Keep recorded observations and evaluator truth in separate stores when replaying navigation results.
