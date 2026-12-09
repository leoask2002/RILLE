# Verify the submitted imagery and regenerate the source figures

## Submitted PDF

Use the PDF provided through the conference. The [payload manifest](figure-payload-validation.json) pins its SHA-256 and all eleven figures. The verifier checks the decoded RGB arrays for Figures 2, 4–6 and the five component exposures of Figure 10. It also checks the seven vector drawing streams and their resolved PDF resources, including embedded fonts and image objects. The commands use CPython 3.12, pypdf 6.10.0 and Pillow 12.3.0. An optional extraction writes decoded images from the local PDF.

```powershell
py -3.12 -m venv .paper3-figpdf
$figpdf = (Resolve-Path '.paper3-figpdf/Scripts/python.exe').Path
& $figpdf -I -m pip --isolated install --only-binary=:all: pypdf==6.10.0 Pillow==12.3.0 reportlab==4.4.9 numpy==2.3.5
& $figpdf -I -B benchmarks/scitech-paper3/verify_submitted_figures.py `
  --pdf 'D:\review\submitted-v18.pdf' --extract 'D:\review\embedded-figure-payloads'
```

The audited Figure 10 plate contains five exact images. The exterior panel is an unaltered crop of Isaac Sim RTX replay frame 14 from two independent MuJoCo Warp rover worlds, at solver tick 240 and 1.200 s delivery. The two stereo pairs are separately timed scored kinematic captures. The sealed left-fork packet is `349b6acc6803195ffbd125bf`, acquired at 79,919,915,950 ns and delivered at 80,219,915,950 ns. The sealed 200 m diagonal packet is `6d5dace75ac376c64a5967fc`, acquired at 16,273,585,616 ns and delivered at 16,573,585,616 ns. The [supporting replay receipt](supporting-replay-validation.json) describes the paired observation population.

## Trace Figure 10 back to the separate captures

Use the figure verification environment above. Run this check in the evaluator workspace with the three digest-pinned ZIPs. The project custodian supplies the original Figure 10 plate intake, the four-route observation ZIP and the eight-file supplement `SciTech-Paper3-V18-Figure10-native-source-custody.private.zip`.

```powershell
& $figpdf -I -B benchmarks/scitech-paper3/audit_figure10_capture.py `
  --pdf 'D:\review\submitted-v18.pdf' `
  --native-custody 'D:\review\evaluator\SciTech-Paper3-V18-Figure10-native-source-custody.private.zip' `
  --plate-intake 'D:\review\evaluator\SciTech-Paper3-v18-figure10-inputs.private.zip' `
  --supporting-intake 'D:\review\evaluator\SciTech-Paper3-v18-four-route-observations.private.zip'
```

The audit matches the exterior frame to its solver, IMU and video clocks, then reproduces the exact 1,676×894 RGB crop. It checks the four stereo eyes against the same sealed media and calibration used by the detached scores. Packet metadata is identical after excluding recorded processing wall time. The [capture receipt](figure10-capture-validation.json) lists the three archive hashes and all five submitted image hashes.

### Fresh RTX replay of the exterior

Two new full Isaac Sim 5.1.0.0 RTX replays used the original trajectory, prepared scene, Sun and camera settings, Kit experience, RTX 5090 Laptop GPU and driver 610.74. All 432 exterior frame assignments, solver and IMU clocks, camera poses and camera-matrix errors matched the archive in both repeats. The 12 onboard witness images kept their original solver and delivery clocks. These witness images belong to the exterior replay and are separate from the four kinematic eyes in Figure 10.

Fresh RTX pixels varied across all three pairwise checks. Each comparison had zero byte-identical PNGs among 432 exterior frames and 12 onboard images. On the 1,676×894 Figure 10 exterior crop, the mean absolute per-channel errors were 0.197 and 0.173 on a 0–255 scale against the archival crop, and 0.140 between the two fresh runs. The P95 of the maximum channel error per pixel was one count in all three comparisons. The maximum errors were 97, 106 and 63 counts, respectively. The original archived frame supplies the exact submitted crop. [Fresh replay receipt](figure10-rerender-validation.json).

Run the comparator in the pinned figure environment with the authorized replay directories and their matching guard output. The original and fresh renders each contain the image manifest, runtime log and frame folder.

```powershell
& $figpdf -I -B benchmarks/scitech-paper3/compare_figure10_rerender.py `
  --original 'D:\review\archived-render' --fresh 'D:\review\fresh-render' `
  --owner 'D:\review\fresh-render-owner' --output 'D:\review\replay-comparison.json' `
  --expect-submitted-crop
```

Omit `--expect-submitted-crop` when comparing two fresh runs. This audit covers the Isaac Sim RTX illustration. The separately qualified 13-drive kinematic campaign uses its own renderer and digest checks.

### Archived physics and controller audit

The original trajectory contains 25,225 delivery windows for two independent MuJoCo Warp rover worlds. The audit verifies its route and ground hashes, reconstructs along-track and cross-track motion from positions, and checks all 45 waypoint dwells per rover. Both rovers exceeded 200 m of net progress, and every verified dwell lasted eight seconds. The IMU samples preceded their integrated delivery timestamps by exactly 5 ms. This audit uses the archived trace. The fresh CUDA attempt exited before physics on this workstation after Windows Code Integrity rejected the unsigned pinned MuJoCo DLL. [Results and launch limitation](figure10-physics-validation.json).

Run the audit in a Python 3.12 environment with NumPy 2.2.6 and the two original ZIPs from the authorized custodian. The plant ZIP is part of the existing actor intake.

```powershell
py -3.12 -I -B benchmarks/scitech-paper3/audit_figure10_physics.py `
  --native-custody 'D:\review\evaluator\SciTech-Paper3-V18-Figure10-native-source-custody.private.zip' `
  --plant-intake 'D:\review\actor-downloads\SciTech-Paper3-v18-plant-route-and-mesh.private.zip'
```

The command recomputes the position, braking, tilt and sampled force statistics. The contact counts and overflow flags in the output are from the original solver receipt. This portable run supplied illustration motion. The scored localization experiments use separate inputs and workflows.

## Preserve the compressed payload of each final raster plate

Figures 2 and 4–6 can also be recovered as PNGs whose image-data streams preserve the exact compressed bytes in the submitted PDF. This is useful when verifying the image payload after inclusion in a new TeX document. The recovery creates new PNG containers and reports the original page number and exact placement matrix in PDF points. The original editable layers, source layout files and ancillary PNG metadata remain outside this recovery.

From the repository root, use Python 3.12 with pypdf 6.4.0 and Pillow 13.0.0. The test round trip uses pdfTeX 1.40.29 as shipped with TeX Live 2026.

```powershell
$tool = (Resolve-Path 'benchmarks/scitech-paper3/recover_raster_streams.py').Path
$submitted = 'D:\review\submitted-v18.pdf'
$figures = 'D:\review\recovered-raster-streams'
py -3.12 -I -B $tool --pdf $submitted --output $figures
Push-Location $figures
try {
    pdflatex -no-shell-escape -halt-on-error -interaction=nonstopmode raster-roundtrip.tex
    if ($LASTEXITCODE -ne 0) { throw 'Figure proof did not compile.' }
} finally {
    Pop-Location
}
py -3.12 -I -B $tool --pdf $submitted --verify-roundtrip "$figures/raster-roundtrip.pdf"
```

The original PDF hash, four RGB arrays and four re-embedded compressed streams all matched in the [round-trip receipt](raster-roundtrip-validation.json). A different manuscript or proof is rejected. Use the scientific source audits below to check the plotted observations, positions and support masks.

## Trace the Figure 2 traverse and camera panels

After extracting the submitted pixels and running the [detached score restore](DETACHED-SCORE.md), run this check in the evaluator workspace. Set the three paths to the extracted pixels, detached `launch-002` attempt and sealed observation archive. The command uses its own environment with Pillow 11.3.0 and NumPy 2.2.6.

```powershell
py -3.12 -m venv .paper3-figure02
$figureAuditPython = (Resolve-Path '.paper3-figure02/Scripts/python.exe').Path
& $figureAuditPython -I -m pip --isolated install --only-binary=:all: Pillow==11.3.0 numpy==2.2.6
& $figureAuditPython -I -B benchmarks/scitech-paper3/audit_figure02_lineage.py `
  --plate "$extracted/figure-02-submitted.png" --detached-attempt $attempt `
  --observations "$recordings/sealed-observations-and-decisions.private.zip"
```

The verifier checks the submitted RGB, detached route, canonical score and observation-archive hashes. Each camera panel uniquely matches the expected left image among all 422 camera arrays, covering the first, middle and final delivered packets. All 211 simulator path samples, 206 propagated-belief samples, and all 20 samples in each of the three proposal-error series agree with the submitted colored plot strokes at the pixel tolerances in the script. These tests establish the data drawn in the submitted figure. The later raster composition remains available through exact extraction from the PDF. [Figure 2 lineage receipt](figure02-lineage-validation.json).

## Rebuild the vector figures

The [vector source kit](paper3-v18-vector-figure-source.zip) regenerates Figures 1, 3, 7–9 and 11 from the public benchmark scalars. Use the Times New Roman regular and bold files from the verified Windows installation. The builder checks both font hashes. The [encoded resources and source PDF hashes](figure-payload-validation.json) are tested against the frozen submission.

```powershell
$package = (Resolve-Path 'benchmarks/scitech-paper3').Path
$vector = 'D:\review\vector-figure-sources'
Expand-Archive -LiteralPath "$package/paper3-v18-vector-figure-source.zip" -DestinationPath $vector
& $figpdf -I -B "$vector/rebuild_vector_figures.py" --benchmark-data $package
& $figpdf -I -B "$package/verify_submitted_figures.py" `
  --pdf 'D:\review\submitted-v18.pdf' --rebuilt-vectors "$vector/figures"
```

The controlled Figure 10 intake contains the original exterior still, the two original stereo packet arrays with their timing records, and the matched display scores. Its SHA-256 is `540dad4ecb96efd0d561f7e46af114ed35bc2356beb6b7e09c19131876f01598`. Obtain it from the custodian and extract it in the controlled evaluation workspace. With a fresh vector source extraction, add `--controlled-plate-intake D:\review\controlled-plate-inputs` to the builder and `--rebuilt-plate "$vector/figures/cnnb-rille-plate.pdf"` to the verifier. The seven regenerated source PDFs matched the archived PDFs byte-for-byte, and their drawing streams and resolved resources match the figures embedded in the submission.

## Original source exports

Extract the [figure source kit](paper3-v18-figure-sources.zip) to a new directory. Use the [Windows receiver runtime](WINDOWS-RECEIVER.md), Windows Segoe UI and Segoe UI Bold, the prepared [closed-loop source stage](CLOSED-LOOP.md), and the completed [detached score restore](DETACHED-SCORE.md). Run the orbital export in the evaluator workspace. Its paths and proposal overlays are derived from detached scores and the pinned orbital intensity product.

```powershell
$fig = 'D:\review\figure-sources'
$stage = 'D:\review\v18-closed-loop-stage'
$evaluated = 'D:\review\evaluator\v18-score-restore\rille1-200m-scale-20261208-001'
Expand-Archive 'benchmarks/scitech-paper3/paper3-v18-figure-sources.zip' -DestinationPath $fig
& $receiverPython -E -s -B "$fig/reproduce_v18_figure_sources.py" orbital `
  --stage $stage --inputs $evaluated --output 'D:\review\orbital-figures'
```

For stereo, the custodian stages the four opening views, their calibration and public belief trace. The stereo worker receives those packets and two separately scored display scalars. The worker's stage excludes the terrain mesh and evaluator journals.

```powershell
$stereo = 'D:\review\figure-stereo-intake'
& $receiverPython -I -B "$fig/prepare_stereo_figure.py" `
  --closed-loop-stage $stage --evaluated-rover-03 "$evaluated/rover-03" --output $stereo
$env:CUDA_VISIBLE_DEVICES = '-1'
$env:OMP_NUM_THREADS = '1'
$env:OPENBLAS_NUM_THREADS = '1'
& $receiverPython -E -s -B "$fig/reproduce_v18_figure_sources.py" stereo `
  --stage "$stereo/stereo-actor-stage" --inputs "$stereo/stereo-actor-inputs" `
  --output 'D:\review\stereo-figure'
& $figpdf -I -B benchmarks/scitech-paper3/verify_submitted_figures.py `
  --pdf 'D:\review\submitted-v18.pdf' `
  --legacy-stereo 'D:\review\stereo-figure\notion-stereo-support.png'
```

The three regenerated PNGs match the archived source exports byte for byte. Figures 4–6 use those scientific inputs in a later submission layout. The PDF extractor returns the later layout as submitted, and the stereo check verifies all 4,225 cell centers across the two layouts, including 664 occupied cells and 5 rover-marker cells. For Figures 2 and 4–6, the exact final raster pixels are recoverable from the submitted PDF. The later composition sources remain unavailable. The three original area and stereo source exports above cover Figures 4–6.

## Check the submitted Figures 4–6 against the regenerated exports

Set `$extracted`, `$orbitalFigures`, and `$stereoFigure` to the directories containing the extracted submitted plate images and the three regenerated PNGs above. Use the same pinned Windows receiver environment used to regenerate the exports.

```powershell
& $receiverPython -I -B benchmarks/scitech-paper3/audit_figure04_06_lineage.py `
  --extracted $extracted --orbital $orbitalFigures --stereo $stereoFigure
```

The script first checks all six exact input hashes. For the four orbital panels, it fits affine transforms using four fifths of the image matches and measures the remaining matches separately. Held-out inlier P95 is 0.54–0.71 px across the four panels. Seven Figure 4 track colors and five inset points have enough visible ink to check. The two Figure 5 proposal overlays also agree after allowing the submitted CNN-B color change. The four Figure 6 grayscale support masks match their corresponding source views at 0.939–0.967 intersection over union. For each mask, all three alternate views score lower. The [panel lineage receipt](figure04-06-lineage-validation.json) records the counts and differences.

The four direct crop-and-affine resamplers tested reproduced only 60.2–72.6% of RGB pixels in the overlapping orbital panels. The affine fits and support masks verify source lineage and layout correspondence. Exact submitted pixels can be extracted from the PDF as above. Absolute lunar registration and the original later composition remain outside this check.
