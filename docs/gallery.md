# Rover replay and sensor gallery

[Surface portrait](#surface-portrait) · [Watch the flyby](#change-4-rover-flyby) · [Drive replay](#seam-crossing-replay) · [Camera outputs](#camera-evidence) · [Paper figures](#measured-paper-figures)

## Surface portrait

[![Front-quarter view of two parked engineering rovers, with long shadows on the Chang’e‑4 S1 terrain](../media/showcase/s1-surface-portrait.jpg)](../media/showcase/s1-surface-portrait.jpg)

The foreground stereo mast and wheels use the project’s exterior mesh. The terrain behind them comes from the released 20 m × 20 m S1 elevation crop. A low, finite solar disk casts the long shadows. One diffuse reflection lights shaded surfaces, and a procedural surface normal adds fine grain. This is a parked display scene. For the shared Atlas‑039 drive with synchronized wheel and IMU measurements, see the [native experiment in the preprint](https://arxiv.org/html/2612.01146v1#S5.SS3).

With the same S1 ZIP and Warp environment as the [flyby](#rebuild-the-flyby), reproduce the 1,920 × 826 composition from a current checkout. The published JPEG used Warp 1.8.1 on CUDA, NumPy 2.2.6, Pillow 11.3.0 and 256 samples per pixel. Omit the device option for the CPU renderer.

```bash
python examples/render_s1_portrait.py RILLE-CE4-S1-terrain-cc-by-4.0.zip out/s1-surface-portrait.jpg --device cuda:0
```

Terrain by Yue Zongyu, Yueyang Li, Wenzhe Fa and Bojun Jia. [Datasets, changes and CC BY 4.0 attribution](#change-4-s1-terrain) · [Image and model provenance](../media/showcase/README.md)

## Chang'e-4 rover flyby

[![Five-second camera orbit around two parked rovers on the public Chang’e‑4 S1 terrain](../media/showcase/s1-flyby-preview.gif)](../media/showcase/s1-rover-flyby.mp4)

[Watch the MP4](../media/showcase/s1-rover-flyby.mp4) · [Front-quarter still](../media/showcase/s1-rover-flyby.jpg) · [Wide still](../media/showcase/s1-rover-wide.jpg) · [Terrain inputs and credits](#change-4-s1-terrain)

This inspection flyby reuses the detailed rover exterior geometry from the paper work. The ground is the public S1 scene's 5 cm elevation mesh. The released orthomosaic supplies a bounded tint on supported faces. Procedural grain and a fixed display light give the surface context. The rovers are parked for this camera move, and the renderer settings are for visualization.

The full Atlas-039 experiments use different terrain and motion. The paper describes the archived 200 m portable drives and their synchronized replay. The closed-loop shared scene and its 10 m per-rover telemetry are documented below. [Native and portable experiments](https://arxiv.org/html/2612.01146v1#S5.SS3)

### Rebuild the flyby

Download the RC1 S1 ZIP below and use a current source checkout. Install the [Warp render profile](setup.md#choose-a-workload) and Pillow 12.3.0, then run the example with the profile's Python. It checks the public terrain archive SHA-256 and loads the included project-authored exterior mesh. The flyby frames use the CPU by default. Select `--device cuda:0` for a supported CUDA setup.

```bash
python examples/render_s1_flyby.py RILLE-CE4-S1-terrain-cc-by-4.0.zip out/s1-flyby
ffmpeg -framerate 24 -i out/s1-flyby/frame-%04d.png -map_metadata -1 \
  -c:v libx264 -crf 19 -pix_fmt yuv420p -movflags +faststart out/s1-flyby.mp4
```

The exterior mesh uses the project [MIT license](../LICENSE). The combined flyby and stills use [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) with the S1 dataset credits below. [Media origin and SHA-256](../media/showcase/README.md)

## Rover profiles

![The compact four-wheel, survey six-wheel, and custom guest MuJoCo models on the authored fixture](../media/authored-rover-profiles.png)

Each model is rendered separately after 1.5 seconds of CPU settling on the public fixture. The inspection perspective uses MuJoCo display lighting. The camera evidence below uses RILLE's finite-Sun direct-light renderer.

## Seam-crossing replay

[![Inline preview of three independently recorded rover paths and their forward progress](../media/authored-rover-replay-preview.gif)](../media/authored-rover-replay.mp4)

[Full MP4](../media/authored-rover-replay.mp4) · [High-resolution poster](../media/authored-rover-replay.png) · [Scaling plots](../benchmarks/README.md)

Three separate MuJoCo CPU drives cross the same authored tile edge and brake. The animation uses the recorded positions and simulation clock. The 10.8-second MP4 plays the sampled forward progress through 22.1 seconds of simulation. The shaded background is the authored heightfield preview.

| Profile | Terminal east (m) | Terminal speed (mm/s) | Full drive duration (sim s) |
| --- | ---: | ---: | ---: |
| Compact four-wheel | 3.90034 | 1.06 | 18.20 |
| Survey six-wheel | 3.90028 | 1.40 | 23.66 |
| Editable guest rover | 3.90010 | 18.58 | 18.42 |

All three passed the seam, clearance and braking criteria. The guest drive also checked the bound camera pose and IMU readback. Start with the [rover migration guide](terrain-and-rovers.md#bring-your-rover) to extend the same fixture with your own rover.

## Camera evidence

![Direct-light render and the matching solar-visibility and valid-hit masks](media/authored-scene.png)

The matching masks separate dark terrain from sky and record the fraction of visible solar rays. [Render a new camera or Sun](terrain-and-rovers.md#camera-and-sun) and save the case file alongside the outputs.

## Chang'e-4 S1 terrain

![Local elevation and available orthomosaic texture for the released 20 m by 20 m S1 scene](../media/ce4-s1-terrain.png)

The elevation grid uses local metres with 5 cm source posts. Contours are spaced at 10 cm in elevation. The second panel samples the released texture on supported mesh vertices and leaves unsupported areas pale. The bundle labels the texture registration as provisional. The two panels visualize the released terrain and recorded appearance support. They provide no radiometric or absolute position qualification.

The two source datasets use [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). RILLE crops and transforms the elevation grid into the local frame, crops and translates the orthomosaic, and masks areas without texture support. This figure is also available under CC BY 4.0 with these credits.

- Yue Zongyu, *CE-4 PanCam DEM*. [DOI 10.5281/zenodo.3389792](https://doi.org/10.5281/zenodo.3389792)
- Yueyang Li, Wenzhe Fa, and Bojun Jia, *Morphological Characterization of Decimeter- to Hectometer-Scale Impact Craters at the Chang’E-3/4/5 Landing Sites*. [DOI 10.5281/zenodo.7645560](https://doi.org/10.5281/zenodo.7645560)

Download `RILLE-CE4-S1-terrain-cc-by-4.0.zip` from the [v0.1.0rc1 release](https://github.com/leoask2002/RILLE/releases/tag/v0.1.0rc1). From the current source checkout, use the plotting environment below. The figure script verifies the archive SHA-256.

```bash
python -m pip install matplotlib==3.10.3 numpy==1.26.0 Pillow==11.3.0
python examples/plot_s1_terrain.py RILLE-CE4-S1-terrain-cc-by-4.0.zip out/gallery/ce4-s1-terrain.png
```

## Measured paper figures

The review's scaling figure is reproduced below from the public benchmark measurements. The published companion reports the contact test, the shared native drive with synchronized telemetry, and a separately simulated 200 m portable drive shown in RTX replay. [Contact and scaling](https://arxiv.org/html/2612.01146v1#S4) · [Native and portable drive results](https://arxiv.org/html/2612.01146v1#S5.SS3)

The paper's contact comparison at tick 5,173 reports a single prism. Its full route table reports separate 4,096-world trajectory, braking, and latency measurements. [Contact methods and measurements](https://arxiv.org/html/2612.01146v1#S4).

[![CPU and CUDA throughput and 50 ms control deadline across independent rover worlds](../media/qualified-scaling.png)](../benchmarks/README.md)

The revised scaling plot uses the public [portable-state data](../benchmarks/portable-state.csv). Run `python benchmarks/project.py --figure out/portable-envelope.svg` to regenerate the SVG version from the same rows. The [benchmark reference](../benchmarks/README.md) explains the control deadline, packed-state timing, and contact checks. The [preprint's native section](https://arxiv.org/html/2612.01146v1#S5) presents the flight-view evidence and the separate Atlas-039 rover and sensor results. [Native entry points and data access](atlas039-reproduction.md).

| Atlas-039 study | Result and scope |
| --- | --- |
| Shared Isaac Sim scene | Two rovers drove 10.0242 m and 10.0246 m. Each produced 13,280 simulated IMU samples. |
| Portable CUDA long drive | Two independent worlds reached 200.064 m and 200.016 m. A separate replay produced the synchronized rover and sensor views. |
| Opposite-Sun shadow check | Inferred rock closure improved balanced accuracy from 87.15% to 95.34% in one flight view and reduced it from 85.33% to 75.29% under the opposite Sun. |

These studies use controlled Atlas inputs. The route distances describe simulated motion, and the shadow measurements describe local held shadow evidence on fixed receiver masks. [Native and flight protocols](https://arxiv.org/html/2612.01146v1#S5).

## Rebuild the gallery

Activate a Python 3.12 environment with the hashed CPU drive lock from the [setup guide](setup.md). Run from the checkout with a fresh output directory.

```bash
rille-scene export out/gallery/scene
rille-scene run out/gallery/scene --rover compact-four --output out/gallery/compact.json
rille-scene run out/gallery/scene --rover survey-six --output out/gallery/six.json
rille-scene profiles --custom --output out/gallery/profiles.json
rille-scene export out/gallery/guest-scene --profiles out/gallery/profiles.json
rille-scene run out/gallery/guest-scene --rover byor-survey-proxy --output out/gallery/guest.json

python -m pip install matplotlib==3.10.7 numpy==2.2.6 Pillow==13.0.0 imageio-ffmpeg==0.6.0
python examples/render_rover_gallery.py out/gallery out/gallery/media
```

The render produces a PNG poster and an H.264 MP4 from the three drive receipts and `scene/fixed-sun.ppm`. To reproduce the inline preview with the installed FFmpeg executable, apply this filter to the MP4.

```bash
ffmpeg -i out/gallery/media/authored-rover-replay.mp4 \
  -vf 'fps=6,scale=640:-1:flags=lanczos,split[x][y];[x]palettegen=stats_mode=diff[p];[y][p]paletteuse=dither=bayer:bayer_scale=4' \
  -loop 0 out/gallery/media/authored-rover-replay-preview.gif
```

`python -c "import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())"` prints the FFmpeg executable path if it is absent from PATH.

From the current source checkout, generate the three profile stills from the exported bundles. This uses a working MuJoCo OpenGL context, including for offscreen rendering. The drive itself can run headless without creating this context.

```bash
python examples/render_rover_profiles.py out/gallery out/gallery/media/authored-rover-profiles.png
```

Keep the receipts with visualizations from modified scenes. The rover profiles and replay use the project-authored terrain and retain the [MIT license](../LICENSE).
