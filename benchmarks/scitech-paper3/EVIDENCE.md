# Submitted V18 evidence by table and figure

The submitted PDF is fixed at SHA-256 0d91cb5d9a9306f7a898aea9fa66c1399cdb63ed7a550a5fac9031fcbda55f57.

| Submitted item | Reproduction evidence |
| --- | --- |
| Main 200 m rows of Table 1, Tables 2–3, Fig. 3 | [Closed-loop reproduction](CLOSED-LOOP.md) with the [fresh CUDA render and detached score](fresh-render-validation.json) for the demonstration, all eight offset runs and all four centered controls. [Exact route mesh rebuild](REBUILD-ROUTE-MESH.md), [Exact orbital map rebuild](REBUILD-ORBITAL.md), [kinematic renderer startup](KINEMATIC-RENDERER.md), [detached score restore](DETACHED-SCORE.md) and [public scalar check](audit_submitted.py). |
| Earlier four-route rows of Tables 1 and 6, Fig. 8 | [Executable supporting replay](SUPPORTING-REPLAY.md) and [detached evidence](supporting-replay-validation.json) on 26 archived queries across 23 distinct media hashes. |
| Paid-sense row of Table 1 and paid-sensing panel in Fig. 9 | [Executable supporting replay](SUPPORTING-REPLAY.md) and [detached evidence](supporting-replay-validation.json) on all 20 assignments, including 16 paired cases at one stop. |
| Tables 4–5 | The [proposal receiver source](paper3-v18-proposal-source.zip) verifies the archived source and inputs. The [fresh CUDA receipt](fresh-render-validation.json) checks kinematic motion, sensor clocks and zero learned position updates. |
| Table 6 demonstration, Table 8 and Fig. 7 | [Threshold and tail checks](audit_submitted.py) and [seeded bootstrap and distribution check](audit_bootstrap.py). |
| Table 7 | [Published Censible Mars flight results](https://doi.org/10.1109/ICRA57147.2024.10611697). The lunar-simulation experiments use the local implementation with matched common inputs. |
| Table 9 and held-scan panel in Fig. 9 | [Held branch and scan detached re-score](HELD-CONTROLS.md) regenerates both held scorecards and their per-attempt results. [Apollo scan inference](HELD-SCAN-INFERENCE.md) re-encodes the archived observations and regenerates all 1,536 scan-policy decisions before detached scoring. The [short-route and native shadow verifier](SHORT-NATIVE-CONTROLS.md) reproduces the remaining Table 9 scorecards from archived traces and forecasts. The [native shadow inference workflow](NATIVE-SHADOW-INFERENCE.md) regenerates the native forecasts and preserves a separate fresh-timing score. [Short-route inference](SHORT-ROUTE-INFERENCE.md) regenerates the six short development rollouts and compares their decisions, trajectories, and timing to the original Linux runs. The [scalar checks](audit_supporting.py) verify the published subset. |
| Figs. 2 and 11 | Exact plot inputs from detached scoring and matched motion, positions and sensor bytes in the [fresh CUDA rerun](fresh-render-validation.json). |
| Figs. 4–6 and 10 | [Figure source exports and submitted PDF image audit](FIGURE-REPRODUCTION.md), with original inputs in the [controlled Paper 3 media handoff](https://app.notion.com/43026b72ec87808c8d20e0a7e5a79b63). |
| Fig. 1 and Table 10 | Conceptual pipeline and public simulator, scalar, exact route and media entry points in the [reviewer README](README.md). |

The public checks require no restricted media. The [full Atlas inventory](https://app.notion.com/p/42b26b72ec878057b1b7f6b9063da871#42c26b72ec8780f08d04d5b29365cef7) and exact project inputs are access-controlled. Detached evaluator journals stay separate from prediction inputs. Use the approved contact channel for this submission to request reviewer access.
