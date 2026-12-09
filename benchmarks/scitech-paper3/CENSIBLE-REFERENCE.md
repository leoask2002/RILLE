# Verify the original Censible results in Table 7

Nash et al. evaluated 264 Perseverance Navcam panoramas from Jezero crater. Their usual input was five stereo pairs covering 360°, with some panoramas containing three or four pairs. They used 1280×960 downsampled imagery and a 30 m nominal search radius. The reference locations came from an independent mapping team’s alignment of rover orthomosaics to the HiRISE map. [Dataset and benchmark protocol][jpl-protocol].

| Paper 3 Table 7 row | JPL source row | Mean (m) | P99 (m) | Errors over 5 m |
| --- | --- | ---: | ---: | ---: |
| Full configuration | Table I, modified Census | 0.36 | 0.93 | 0/264 |
| Single-pair sensitivity | Table III, at most one stereo pair per panorama | 0.88 | 20.09 | 6/264 |

Both source rows are on [PDF page 6][jpl-tables]. Table II reports tied rounded results for the full configuration and the DEM-score ablation. The verifier selects the modified Census row in Table I and the stereo-pair count row in Table III.

## Run the source check

Save the [JPL author PDF][jpl] and use the frozen submitted Paper 3 V18 PDF. From the repository root, run the check in a Python 3.12 environment.

```sh
python -m pip install pypdf==6.4.0
python benchmarks/scitech-paper3/audit_censible_reference.py submitted-v18.pdf jpl-censible.pdf
```

The script checks the full SHA-256 of both PDFs, reads the pinned page of each, and compares all four fields per row. The [validation receipt](censible-reference-validation.json) records the output. The check verifies the transcription of published results.

## Compare the matched lunar experiment

Paper 3 Table 1 measures CNN-B, the project’s local Censible reconstruction, and the propagated prior on the same simulated Chang’e‑4 query roster. Both frontends receive the same query states, prior, stereo, map products, timestamps, 317 candidate centers and three yaw hypotheses. The primary CNN-B arm also consumes timed LiDAR relief. The local method derives an orthomosaic from grayscale stereo disparity and matches intensity and elevation with project costs. A separate 26-query replay gives both frontends common stereo inputs. Use the [supporting replay](SUPPORTING-REPLAY.md) to reproduce that control.

The eight offset drives give 6.87 m, 33.51 m and 6.65 m, respectively. The reported 79.5% reduction uses the first two means from those matched lunar runs. Table 7 documents the original Mars benchmark. Its sensor coverage, geography, reference alignment, candidate search and implementation differ. [Matched study and scalar checks](README.md).

[jpl]: https://robotics.jpl.nasa.gov/media/documents/2024_Global_Localization_ICRA.pdf
[jpl-protocol]: https://robotics.jpl.nasa.gov/media/documents/2024_Global_Localization_ICRA.pdf#page=5
[jpl-tables]: https://robotics.jpl.nasa.gov/media/documents/2024_Global_Localization_ICRA.pdf#page=6
