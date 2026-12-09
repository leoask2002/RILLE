# Rebuild the exact Paper 3 orbital inputs

The two LROC inputs are the Chang’e-4 NAC 5 m DTM and the 1.40 m orthophoto `M1303640934`. Both GeoTIFFs come from the LROC node of NASA’s Planetary Data System. LROC identifies its PDS products as public domain. Credit NASA, GSFC, and the LROC Science Operations Center. The reprojection uses the `CE4_Local0105` coordinate definition associated with the Yue et al. PanCam DEM. It samples elevation and intensity from the two LROC rasters. [LROC product record](https://data.lroc.im-ldi.com/lroc/view_rdr/NAC_DTM_CHANGE4) · [LROC terms and citation guidance](https://www.lroc.im-ldi.com/about/terms) · [PanCam DEM provenance](https://doi.org/10.1029/2019GL085252)

From the RILLE checkout on Windows, set up CPython 3.12 with the pinned Rasterio, GDAL, Pillow and NumPy stack. The successful check used Python 3.12.14, Rasterio 1.4.3 and GDAL 3.9.3.

```powershell
py -3.12 -m venv .paper3-map-venv
$mapPython = (Resolve-Path .paper3-map-venv/Scripts/python.exe).Path
& $mapPython -I -m pip --isolated install --require-hashes --only-binary=:all: `
  --index-url https://pypi.org/simple `
  --requirement benchmarks/scitech-paper3/windows-cp312-orbital-rebuild-requirements.txt
& $mapPython -I -B benchmarks/scitech-paper3/rebuild_orbital_inputs.py `
  --fetch-missing --sources 'D:\review\pds-cache' --output 'D:\review\orbital-products'
```

Use a new output directory under an existing parent. For local source GeoTIFFs, put the original two files in `--sources` and omit `--fetch-missing`. The rebuilder verifies the public input SHA-256 values before mapping, then verifies both `.npz` products and all three transfer ZIPs. The transfer ZIPs retain the submitted filenames and byte layout.

| Output | Role in the experiment |
| --- | --- |
| `february.npz` | Legacy 5 m elevation mesh in the frozen simulator frame |
| `orbital.npz` | The processed 1 m intensity and elevation cache used by localization |
| `SciTech-Paper3-v18-february-dem.01.zip` and `SciTech-Paper3-v18-february-dem.02.zip` | Submitted transport volumes for the legacy elevation mesh |
| `SciTech-Paper3-v18-orbital-intensity.private.zip` | Submitted transport ZIP for the orbital cache |

Place the three verified ZIPs alongside the remaining authorized inputs for the [closed-loop study](CLOSED-LOOP.md) or [archived proposal replay](WINDOWS-RECEIVER.md). The current [rebuild receipt](orbital-rebuild-validation.json) includes reference and output hashes, and records a successful prepare and a 20-query replay with the rebuilt maps. The map tie, exact plant mesh and route, frozen weights, observation tapes and evaluator data are separate inputs. Follow the existing controlled [Paper 3 project handoff](https://app.notion.com/43026b72ec87808c8d20e0a7e5a79b63) for those artifacts.
