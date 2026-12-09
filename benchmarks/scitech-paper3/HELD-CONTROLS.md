# Re-score the archived held Apollo controls

Reproduce the held branch-selection and scan-policy scorecards reported in Table 9 and Fig. 9. The [detached verifier](verify_held_controls.py) reads the sealed historic attempt records and separately restored geometry. It recomputes endpoint errors, success and timing under the original geometric scorer, then verifies the two attempt CSVs, two aggregate CSVs and paired-control JSON byte for byte.

The [separate actor replay](HELD-SCAN-INFERENCE.md) regenerates the 1,536 scan-policy decisions from the captured observations before scoring. The [regional actor replay](HELD-REGIONAL-INFERENCE.md) regenerates the other 216 responses. This page also preserves the archive-only scoring workflow.

## Inputs and run

Use the [detached-score Windows environment](DETACHED-SCORE.md) with CPython 3.12.14 and NumPy 2.2.6. Ask the evaluator custodian for `SciTech-Paper3-v18-held-controls-evaluator-only.private.zip` through the approved submission channel. Its SHA-256 is `843c5351942586d16dcfce54434c67dc891c7062420fce0f00d7144163a69a7c`. The archive has 14 files, including separate geometry, original attempt records, saved regional turn replies and the frozen scan pairs. Its inputs and original output pins are listed in [the manifest](held-control-pins.json). Keep this archive and the restored outputs in the evaluator workspace.

```powershell
& $scorer -E -s -B benchmarks/scitech-paper3/verify_held_controls.py `
  --archive 'D:\review\evaluator\SciTech-Paper3-v18-held-controls-evaluator-only.private.zip' `
  --output 'D:\review\evaluator\held-controls-rescore'
```

The archive and all member hashes are verified before the output is created. The verifier writes the frozen five artifacts using the original scoring and aggregation functions. It checks the conditional heading denominator and the paired outcomes for each comparator.

## Results and interpretation

- The regional branch control covers **216 attempts**, six arms and nine forks in one distinct held geography. The six scheduled-scan arms reach **36, 36, 30, 36, 18 and 0** of 36 goals in the frozen method order. Each arm has 18 distinct heading queries and 36 scheduled scans.
- The scan-policy control covers **1,536 attempts**, four arms and eight forks in a separate held geography. Fixed uncertainty reaches **320/384** goals with **192 scans**. Always-scan reaches the same 320 goals with 384 scans. Never-scan reaches **288/384** with zero scans. Fixed uncertainty adds 32 successes over never-scan and has zero discordant success outcomes with always-scan.

Regional geometry is recomputed directly from the saved actor command. The already-scored scan records preserve the vote and binary heading correctness. The verifier reconstructs the indicated binary heading, checks the original causal delivery rules and scores the resulting branch against the frozen geometry and cached counterbalanced endpoint. This check does not run the actor again or remeasure the original Linux isolation. It preserves the one-shot evaluation. Both controls use stationary fork captures and a geometrically checked 200 m prefix. The check establishes reproducibility of that scoring workload.
