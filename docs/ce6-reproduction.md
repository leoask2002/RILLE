# RILLE 2 · Chang’e‑6

## Windows quickstart

Use 64-bit CPython 3.12 and PowerShell. Start in a short path. The first run fetches hash-pinned Python wheels and the 15.6 MB Map 1 DTM. The scene uses the original 3 cm posts in a fully supported 4.8 × 2.4 m crop. No mission login or GPU is needed for the CPU run.

```powershell
git clone --branch v0.2.0rc1 --depth 1 https://github.com/leoask2002/RILLE.git rille-ce6
Set-Location rille-ce6
py -3.12 scripts/bootstrap.py drive --installer pip --venv .venv-ce6
$py = '.\.venv-ce6\Scripts\python.exe'
& $py -m pip install --only-binary=:all: --require-hashes -r locks/ce6-win-py312.txt -r locks/warp.txt
& $py scripts/ce6/run.py smoke --cache inputs/ce6 --output out/ce6-first --render cpu
```

Look for `RILLE CHANG'E-6 PASS`. Open `scene.json` for the source window, frame, original input and mesh hashes, and credits. `drive.json` records braking, wheel contact, chassis clearance, mount and IMU readbacks, and the simulated route. `camera.json` pins the camera and test Sun and records the RGB, camera-axis depth, validity, normal and solar-visibility products under `camera/`. The camera products use the released standalone Warp finite-Sun renderer. Change `--render cpu` to `--render cuda` to request standalone Warp CUDA on a suitable NVIDIA driver, or omit `--render` for the drive alone.

Repeat offline using `--offline` and a new output directory. To stage Map 1 manually, save the original GeoTIFF in `inputs/ce6`. The launcher accepts only the exact pinned bytes. [Map 1 download and CC BY 4.0 attribution](https://zenodo.org/records/14934337).

## Rebuild the full 1 cm mission grids

The GRAS originals contain 26,232 × 33,354 posts per layer (262.32 × 333.54 m on the delivered affine). The launcher downloads them from the GRAS publisher, verifies the RAR and TIFF SHA‑256 values, and creates 858 haloed tiles per layer without filling nodata. Windows `tar.exe` is used to extract the two RAR members. Allow about 23 GB for compressed inputs, TIFFs, grids and scratch. Run the same command to resume an interrupted tile build.

```powershell
& $py scripts/ce6/run.py full-grid --cache inputs/ce6 --output out/ce6-full --workers 4
& $py scripts/ce6/grid.py query out/ce6-full/dem 29888 7680 29889 7681
```

Use `--offline` when both original TIFFs or both pinned RARs are already in the cache. The expected verification totals are 874,942,128 positions and 1,657 checked seams per layer, with 776,516,169 supported DEM positions and 857,564,299 supported DOM positions. The `verification.json` receipt records the totals and source round-trip checks. [GRAS publisher downloads](https://moon.bao.ac.cn/Moon/CE6SourceData.jsp) · [Mission methods](https://doi.org/10.1038/s41467-025-59443-5).

## Reproduction scope

The public drive is a portable MuJoCo rigid-contact integration test with a scripted controller, a local projected frame and a test lighting pose. The complete source grids preserve pixel positions, sample spacing and measured support. The 1 cm source spacing is distinct from absolute accuracy. The separate corrected-epoch native RILLE 2 benchmark uses proprietary runtime components, author-derived scene products and controlled recordings. The exact 200.204 m traverse, paired model replay and independent geographic transfer scores remain in their original evidence scope. [Third-party notices](../THIRD_PARTY_NOTICES.md).

For Chang’e‑4, use [RILLE 1 v0.1.0rc1](https://github.com/leoask2002/RILLE/releases/tag/v0.1.0rc1). That release retains its S1 CC BY 4.0 download and verified Windows and Ubuntu quickstarts.
