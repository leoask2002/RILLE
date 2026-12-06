# Rover flyby and exterior model

The public flyby uses the detailed RILLE rover exteriors from the paper's render work, with a display camera moving around a parked pair. The ground is the released Chang'e-4 S1 mesh. The exterior is a project-authored VIPER-inspired engineering model. The flyby is a display scene.

| File | Origin |
| --- | --- |
| `rover-exterior.npz` | Flat triangle export of the archived RILLE body and wheel meshes with face colors. The body and wheel sources have SHA-256 `ce8af04fda80a5e37c7f6fed5b46ea83aa0ec7724b4d0f872db4721932955911` and `192bea9eecddf4fe50beeb9344d28610ed37404c83be21d9fcb3b4a39c62866c`. [MIT](../../LICENSE). |
| `s1-rover-flyby.mp4`, `s1-flyby-preview.gif`, `s1-rover-flyby.jpg`, `s1-rover-wide.jpg` | Produced from the pinned public S1 ZIP and the mesh export in [the rendering script](../../examples/render_s1_flyby.py). Warp 1.8.1 CPU produced 120 frames of 960 × 540. The full video plays at 24 fps for 5 seconds. The two stills are frames 35 and 119. |
| `s1-surface-portrait.jpg` | Separate 1,920 × 826 exposure of the same S1 mesh and parked rover placements. The [portrait renderer](../../examples/render_s1_portrait.py) uses a finite solar disk, traced shadows, a diffuse bounce and a display-grain normal. [Camera recipe and dependencies](../../docs/gallery.md#surface-portrait). |

The timing, contact and trajectory measurements are documented in the [preprint](https://arxiv.org/html/2612.01146v1). The [benchmark reference](../../benchmarks/README.md) has the timing data and fixture. The [gallery](../../docs/gallery.md) describes the scope of each visual.

The S1 elevation mesh derives from Yue Zongyu's [CE-4 PanCam DEM](https://doi.org/10.5281/zenodo.3389792). The released texture derives from Yueyang Li, Wenzhe Fa, and Bojun Jia's [Chang’e impact-crater dataset](https://doi.org/10.5281/zenodo.7645560). Both use [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The RILLE release crops and transforms the elevation mesh and crops and translates the texture. The display renderer uses the unchanged released terrain geometry, feathers the texture tint on supported faces, adds procedural grain and renders it under a fixed light. The S1 video, preview and stills are available under CC BY 4.0 with these credits. [Release checksums](https://github.com/leoask2002/RILLE/releases/tag/v0.1.0rc1) · [Full attribution](../../THIRD_PARTY_NOTICES.md) · [Showcase SHA-256](SHA256SUMS)
