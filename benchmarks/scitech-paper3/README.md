# Reproduce the SciTech long-horizon lunar navigation results

[Download the current RILLE source ZIP](https://github.com/leoask2002/RILLE/archive/refs/heads/main.zip), extract it, and run the commands below from the extracted `RILLE-…` directory. A [verified 12.8 MB snapshot](https://codeload.github.com/leoask2002/RILLE/zip/75d22aa2e54e8b51b87639c8b42c924d140de6d9) is pinned to a tested commit with [88 reviewer-kit file hashes](https://github.com/leoask2002/RILLE/blob/75d22aa2e54e8b51b87639c8b42c924d140de6d9/benchmarks/scitech-paper3/SHA256SUMS). Both carry the kit under `benchmarks/scitech-paper3`.

Use the [reviewer intake guide](REVIEWER-INTAKE.md) to identify and verify the exact archives for each workload. It lists separate actor, archived-recording and evaluator inputs and links to the full Atlas transfer.

The [Linux receiver](LINUX-RECEIVER.md) documents an independently booted Ubuntu replay of archived results.

[Figure reproduction](FIGURE-REPRODUCTION.md) includes the original source exporters, a verifier covering all eleven submitted figures, and a byte-exact rebuild of the six public-data figures. The [supporting replay guide](SUPPORTING-REPLAY.md) provides the four-route and paid-sensing launch and scoring commands. The [held-controls check](HELD-CONTROLS.md) independently re-scores the sealed Apollo branch and scan decisions. The [short-route and native shadow replay](SHORT-NATIVE-CONTROLS.md) verifies the remaining Table 9 results. The [native inference workflow](NATIVE-SHADOW-INFERENCE.md) regenerates those shadow forecasts from the original actor-side sensor records. The [short-route inference workflow](SHORT-ROUTE-INFERENCE.md) reruns the six short development assignments from their frozen checkpoints. The [Apollo scan inference workflow](HELD-SCAN-INFERENCE.md) regenerates all 1,536 held scan-policy votes and turns. The [regional held replay](HELD-REGIONAL-INFERENCE.md) independently regenerates the 216 scheduled-scan responses.

This companion is keyed to *Autonomous Long-horizon Lunar Navigation Through Latent Space Reinforcement Learning Exploration*, submitted PDF SHA-256 0d91cb5d9a9306f7a898aea9fa66c1399cdb63ed7a550a5fac9031fcbda55f57. Appendix F and Table 10 describe the reproduction paths. The [table and figure evidence index](EVIDENCE.md) links to each check and identifies its scope.

## Quick check

Use Python 3.12 or newer. From the repository root, run the first two checks without dependencies, a GPU, or an account. A further dependency-free check reconstructs the supporting controls. The bootstrap script reproduces the paper’s seeded 20,000-resample interval and uses NumPy 2.2.6. Use py instead of python3 on Windows if required.

    python3 benchmarks/scitech-paper3/audit_submitted.py
    python3 benchmarks/scitech-paper3/audit_aggregates.py
    python3 benchmarks/scitech-paper3/audit_supporting.py
    python3 -m pip install numpy==2.2.6
    python3 benchmarks/scitech-paper3/audit_bootstrap.py

The first check uses the published scalar derivatives. The second checks the earlier matched replay, charged-sensing and held-scan controls. The supporting-controls script checks Table 9 from redacted receipt rows. The bootstrap script checks the equal-drive-weighted empirical distribution and whole-drive bootstrap stratified by prior-offset sign. See SHA256SUMS for individual package hashes. The arm order is frozen CNN-B, project-local Censible reproduction, and propagated prior.

| Submitted evidence | Reproduction entry point |
| --- | --- |
| Table 1, 336 offset queries and 138 centered queries | proposal-errors-m.csv and audit_submitted.py. The eight offset means are 6.87, 33.51 and 6.65 m. CNN-B leads the local comparator on 326/336 queries and all eight drive means. |
| Table 1 and Table 6, 20-query demonstration | full-drive-proposals.csv and audit_submitted.py. The mean, interpolated P95 and count within 5 m come from the same paired observations. |
| Table 1 and Table 6, earlier common stereo and paid sensing | figure-data/ and audit_aggregates.py. audit_submitted.py computes the earlier 26-query P95 and 5 m counts. |
| Tables 2–3 and Fig. 3 | full-drive-summary.json, repeatability-per-drive.csv, centered-summary.csv and audit_submitted.py. The 5 m gate gives 1/1, 1/8 and 0/4 valid arrivals, respectively. The 200.013 m demonstration ended 1.363 m from the goal. |
| Table 7 | Original Mars measurements from the published [Censible study](https://doi.org/10.1109/ICRA57147.2024.10611697), Tables I and III. |
| Table 8 and Fig. 7 | proposal-errors-m.csv and audit_submitted.py. Each offset drive contributes equal weight. audit_bootstrap.py also reconstructs the 24.54–28.59 m interval for the conditional paired mean difference. |
| Table 9 | Run audit_supporting.py against supporting-controls.json. It covers 6/6 short arrivals, 78 frozen feature deliveries, 492 ready native camera windows, the held branch arms, and the paired scan outcomes. It pins the underlying project receipts by SHA-256. |

The proposal comparison uses one simulated Chang’e-4 development geography. Neither localization frontend applied a map-position update on the 200 m course. Endpoint outcomes belong to the shared D* Lite controller. This run uses time-delivered stereo and LiDAR, a kinematic executor, and detached scoring. The 200 m course has zero native wheel, IMU or contact-qualified steps.

The scalar audit also checks the propagated prior directly. Across all 336 offset queries, CNN-B was closer on 87 and the prior on 249. With each drive weighted equally, CNN-B’s mean error was 0.23 m higher overall, 1.09 m lower in the −5 m east-offset group and 1.54 m higher in the +5 m group. The prior was closer than the local Censible reproduction on 326 of the same queries, with 3 ties. [Matched scalar checks](audit_submitted.py) · [Command-belief verification](DETACHED-SCORE.md#verify-the-command-only-controller-belief).

## Run the public simulator

Start from [RILLE v0.1.0rc1](https://github.com/leoask2002/RILLE/releases/tag/v0.1.0rc1) and its [installation guide](../../docs/start-here.md). That release contains an authored portable dynamics fixture, the S1 Chang’e-4 sample, and the separate native receiver. The submitted navigation comparison uses the exact Atlas-039 route, observation packs and model pins described below.

## Reproduce the exact Atlas-039 navigation runs

The [Windows receiver setup](WINDOWS-RECEIVER.md) pins the 28 official wheels needed for archive replay. The [isolated receiver receipt](windows-receiver-validation.json) verifies all 494 paired proposals in a fresh Python environment.

The [Paper 3 project evidence page](https://app.notion.com/p/43026b72ec87808c8d20e0a7e5a79b63#43026b72ec87813986ead614982b0bfd) and the [LODESTAR reproduction runbooks](https://github.com/leoask2002/LODESTAR/blob/d884a86d73eb4021a9480fa6e9ef45d507379d64/docs/reproduction/README.md) are the controlled-access entry points. The [Paper 3 handoff](https://app.notion.com/43026b72ec87808c8d20e0a7e5a79b63) holds the processed map and observation inputs. The [proposal source](paper3-v18-proposal-source.zip) and [detached scorer source](paper3-v18-score-source.zip) are public. Both keep the protected inputs separate. The [source release receipt](source-release-validation.json) verifies both public archives on Windows. Use the approved contact channel for this submission to request reviewer access.

The [Atlas-039 install guide](../../docs/atlas039-reproduction.md) specifies the frozen scene, tile installer, SHA-256 validation and runtime. Exact replay also needs the route, calibrated stereo and LiDAR packs, registered orbital intensity and elevation, frozen A48 and three CNN-B rankers, baseline implementation, matched inputs and the approved detached scorer. Install the map and verify its manifest before running the renderer. Restore the pinned replay environments and the original control schedule using the 200 m reproduction guide in the Paper 3 evidence page. Run the actor against observations only, seal its predictions and commands, then run the independent scorer with separately mounted renderer reference. The frozen single-drive, eight-offset, and four-centered rosters have distinct outputs and should retain separate denominators.

The release currently verifies the scalar claims above from published derivatives. The full Atlas-039 asset release, model and sensor restore, and bit-for-bit end-to-end replay require the controlled artifacts. An archive digest identifies the recorded bytes. GPU reproducibility requires a run on the target runtime.

For the controlled scoring restore, the owners verified a fresh archive extraction against 13 original attempts and 3,566 sealed packets. Every score field matched except the scorer process ID, and all 13 figure-input files matched byte-for-byte. All 4,089 full Atlas-039 files were checked against the original freeze manifest. A subsequent guarded rerun regenerated and independently scored all 13 submitted 200 m drives on the same RTX 5090 Laptop GPU. The frozen plans, 3,566 sensor packets, calibration, acquisition and delivery clocks, and 494 paired proposal coordinates matched the archive exactly. The scored motion outcomes also matched. The measured frontend processing charge varied between executions, which accounts for every difference in total charged duration. The [fresh-render receipt](fresh-render-validation.json) records the matching units and the startup attempts.

The [orbital rebuild](REBUILD-ORBITAL.md) recreates both submitted orbital inputs and their three transport ZIPs from public LROC archive rasters.

The [full closed-loop recipe](CLOSED-LOOP.md) restores the frozen assets and launches the original controller, creates fresh stereo and LiDAR packets, then scores the results in a detached workspace. Use it for the demonstration and both assigned cohorts.

The [route mesh rebuilder](REBUILD-ROUTE-MESH.md) recovers the exact 200 m heightfield from 80 members in the first controlled Atlas volume.

The [standalone kinematic renderer](KINEMATIC-RENDERER.md) provides the frozen source and four-wheel Windows setup for a reset and a 0.5 m move with the controlled route and mesh. Its relocated CUDA reset matches the submission.

Use the [detached score launcher](DETACHED-SCORE.md) to verify the 13 archived endpoint scorecards and figure inputs. The [isolated evaluator receipt](detached-score-validation.json) records a successful restore with all 3,566 archived packets.

The [supporting replay receipt](supporting-replay-validation.json) records exact regenerated rankings on 26 four-route queries and exact scientific outputs and detached scores for the 20 paid-sense assignments.
