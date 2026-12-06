# Reproduce the Atlas-039 RC3 scene

The [public quickstart](../README.md#quickstart) installs the authored RILLE scene and runs a rover on Ubuntu and Windows. Exact native Atlas-039 downloads are pending redistribution clearance. Project users with access can follow the current private handoff. See [Run RILLE](start-here.md) for the supported options.

| Workload | What to install | What to verify |
| --- | --- | --- |
| Portable rover dynamics and benchmark | RILLE and the pinned `drive` or `scaling` profile | Route, contact, brake and replay with the authored fixture |
| Read the frozen Atlas | Python and optionally the pinned `usd` profile | All 441 tiles and the detailed, decorated orbital and bare orbital OpenUSD stages |
| Rerun native Atlas dynamics and sensors | The [native receiver source](../downloads/RILLE-Atlas039-RC3-native-receiver.zip), Isaac Sim 5.1 with bundled Warp 1.8.2 and a compatible NVIDIA RTX driver | GPU PhysX, RTX, route and contact, calibrated sensor data and timestamps |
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

### Versioned public transport

Use the asset base URL and lowercase transfer inventory SHA-256 from the release announcement after the exact assets are cleared and published. The public download command verifies the original manifest and all listed files before installing the asset tree. The original nested archives are copied intact. Transfer volumes and separately inventoried native launch inputs are packaging metadata outside the 4,089-file freeze.

Ubuntu:

```bash
python3 scripts/atlas039_bundle.py --download-base "$ATLAS_RELEASE_URL" \
    --inventory-sha256 "$ATLAS_INVENTORY_SHA256" --runtime-only \
    --downloads "$HOME/atlas039-downloads" --output "$HOME/atlas039"
```

Windows PowerShell:

```powershell
py -3.12 scripts/atlas039_bundle.py --download-base $AtlasReleaseUrl `
    --inventory-sha256 $AtlasInventorySha256 --runtime-only `
    --downloads "$HOME/atlas039-downloads" --output "$HOME/atlas039"
```

Use `--exact-freeze` when running the same original-manifest verification on a local cache. The installation receipt must report `frozen_files` as **4,089** and `frozen_bytes` as **12,892,923,065**. Keep the download and extraction paths short on Windows. Then use the native receiver commands below.

## Open, drive or rebuild

Keep the extraction-relative paths. The three stage entry points are under `reports/local/ce4-rock-pilot/march/atlas-039`:

- `detailed.usda` for the detailed scene
- `orbital-decorated.usda` for orbital terrain with rocks
- `orbital-bare.usdc` for the orbital surface

In OpenUSD, open the stage with `Usd.Stage.LoadNone` and load selected payloads for the neighborhood you want to inspect. This can open the full map index with a bounded resident scene. See the [USD setup](setup.md).

The private [Atlas-039 RC3 source pin and build runbook](https://github.com/leoask2002/LODESTAR/blob/2e3f8c8dcbec52f3037e3301508bc7e44a7e0100/docs/team/07-atlas039-and-rover-handoff.md) records the seed 2404, eight-worker bake from Atlas-038, locked tools and stage checks. Use an isolated checkout, preserve the specified relative asset paths and create a new output directory for the bake. The lineage from original flight imagery includes earlier reconstruction stages and separately held inputs.

For the native drive, start with the tile 11/14 sample. Keep the recorded rover, calibration, route, time step, lighting and camera settings when reproducing an archived measurement. Qualify collision, wheel contact, braking and sensor clocks before running a different route or chassis.

## Run the native receiver

The [MIT source archive](../downloads/RILLE-Atlas039-RC3-native-receiver.zip) has SHA-256 `2c0daf312daf90ef5fd93c84b83cb0bb4ed737a23d56ace87b289915ff2d6683`. It contains the launch code and runtime source inventory for both platforms. Obtain the tile or full Atlas payload separately through the project handoff. The standalone source can run from its extraction directory.

Set `NATIVE_SOURCE` to a fresh extraction directory on a volume with at least 20 GB free and less than 80% usage. Set `ATLAS_ROOT` to the extracted tile sample or the full Atlas with the sample's native route and calibration files. Use your installed Isaac interpreter, license acceptance record and local GPU lease. The launchers retain their resource checks. Verify the SHA-256 before extraction.

### Ubuntu

```bash
bundle="$PWD/downloads/RILLE-Atlas039-RC3-native-receiver.zip"
printf '%s  %s\n' 2c0daf312daf90ef5fd93c84b83cb0bb4ed737a23d56ace87b289915ff2d6683 "$bundle" | sha256sum --check || exit 1
python3 -m zipfile -e "$bundle" "$NATIVE_SOURCE" || exit 1
launcher="$NATIVE_SOURCE/scripts/assets/run_atlas039_linux_smoke.sh"
bash "$launcher" --verify-only "$NATIVE_SOURCE" "$ATLAS_ROOT" || exit 1
bash "$launcher" "$NATIVE_SOURCE" "$ATLAS_ROOT" "$ISAAC_PYTHON" \
    "$LICENSE_RECORD" "$GPU_LEASE" "$PHYSICAL_GPU" "$KIT_GPU" atlas039-smoke-01
```

### Windows PowerShell

```powershell
$bundle = 'downloads/RILLE-Atlas039-RC3-native-receiver.zip'
$expected = '2c0daf312daf90ef5fd93c84b83cb0bb4ed737a23d56ace87b289915ff2d6683'
if ((Get-FileHash -LiteralPath $bundle -Algorithm SHA256).Hash -ne $expected) {
    throw 'Native receiver source archive verification failed.'
}
Expand-Archive -LiteralPath $bundle -DestinationPath $NativeSource
$launcher = Join-Path $NativeSource 'scripts/assets/atlas039-windows/run-capture-parameterized.ps1'
& $launcher -NativeCheckout $NativeSource -AssetClosureRoot $AtlasRoot -PrepareOnly
& $launcher -NativeCheckout $NativeSource -AssetClosureRoot $AtlasRoot `
    -IsaacPython $IsaacPython -ToolsPython $ToolsPython `
    -SharedGpuSlot $GpuLease -PrivateLicenseRecord $LicenseRecord -Label atlas039-smoke-01
```

`$ToolsPython` is the separate Python interpreter used by the launcher supervisor. Keep the extraction path short on Windows. The launch writes to `reports/local/atlas039-smoke-01` under the extracted source. Use a fresh label on subsequent runs. [Windows runtime setup](https://github.com/leoask2002/LODESTAR/blob/0b47ad65e91d86aa6ac3c5309da9af6e9b0937fc/docs/runbooks/atlas039-workstation-reproduction.md#start-on-windows-from-github) · [Ubuntu runtime setup](https://github.com/leoask2002/LODESTAR/blob/3100ea31275bb72e93597908e0e667b414deece2/docs/runbooks/ce4-atlas039-yoda.md)

The standalone archive ran from fresh extractions on Windows 11 and Yoda Ubuntu 22.04.5 LTS with the tile sample. Each two-rover run completed 83 control windows, saved four exterior frames and eight onboard eye frames, and shut down with exit 0. The Ubuntu host used an RTX 6000 Ada with driver 550.90.12, Isaac Sim 5.1 and Warp 1.8.2. The separate full-package checks installed all 4,089 frozen asset files, including all 441 baked ground tiles, and drove the same screened tile 11/14 corridor from the complete source checkout.

For a custom rover, use the [portable rover geometry and calibration examples](terrain-and-rovers.md#bring-your-rover). Keep recorded observations and evaluator truth in separate stores when replaying navigation results.

## Native asset attribution

- Yue Zongyu, *CE-4 PanCam DEM* (2019), CC BY 4.0. RILLE crops the source DEM, transforms it into the scene frame and bakes visual and collision geometry. [Dataset](https://doi.org/10.5281/zenodo.3389792) · [License](https://creativecommons.org/licenses/by/4.0/)
- Yueyang Li, Wenzhe Fa and Bojun Jia, *Morphological Characterization of Decimeter- to Hectometer-Scale Impact Craters at the Chang’E-3/4/5 Landing Sites* (2023), CC BY 4.0. RILLE crops, registers and textures the S1 scene from the released DOM. [Dataset](https://doi.org/10.5281/zenodo.7645560) · [License](https://creativecommons.org/licenses/by/4.0/)
- NASA/GSFC/Arizona State University, LROC NAC Chang’e-4 completion DTM. RILLE resamples the PDS digital terrain model to the scene frame for coverage outside the detailed reconstruction. [PDS product](https://data.lroc.im-ldi.com/lroc/view_rdr/NAC_DTM_CHANGE4) · [LROC terms and citations](https://www.lroc.im-ldi.com/about/terms)
- Chang’e-4 GRAS imagery was acquired by CNSA and supplied through the Lunar and Planetary Data System operated by NAOC. The frozen Atlas contains derived rock geometry and review archives with embedded flight imagery. Permission for redistribution of those exact materials is pending. [Mission data catalogue](https://clpds.bao.ac.cn/ce5web/searchOrder-ce4En.do)
- Dorrit Hoffleit and Wayne H. Warren Jr., *The Bright Star Catalogue*, Fifth Revised Edition (1991), Yale University Observatory, via the WCSTools BSC5 binary. RILLE transforms catalog directions into the fixed lunar scene frame using NAIF kernels. Redistribution terms for the frozen derived vector table are pending. [Catalogue record](https://heasarc.gsfc.nasa.gov/W3Browse/catalog/bsc5p.html) · [NAIF rules](https://naif.jpl.nasa.gov/naif/rules.html)
