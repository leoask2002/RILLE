# Verify the archived drive scores

Run this check in a workspace reserved for the authorized evaluator. The actor runs from its observation workspace and never receives the evaluator archive. Keep the restored data and individual score outputs in the evaluator workspace.

The [detached scorer source](paper3-v18-score-source.zip) is public. Obtain the two controlled input archives from the project custodian through the approved submission channel. The [Paper 3 project handoff](https://app.notion.com/43026b72ec87808c8d20e0a7e5a79b63) lists the study artifacts.

| Artifact | Contents |
| --- | --- |
| `paper3-v18-score-source.zip` | Frozen scorer, helper, and expected digests |
| `sealed-observations-and-decisions.private.zip` | Sealed observation packets and controller decisions for 13 runs |
| `evaluator-only.private.zip` | Evaluator route reference and independent transition journals |

From the public RILLE checkout, create an isolated environment with Windows x86-64 CPython 3.12 and the pinned NumPy wheel. The verified run used CPython 3.12.14.

```powershell
py -3.12 -m venv .paper3-score-venv
$scorer = (Resolve-Path .paper3-score-venv/Scripts/python.exe).Path
& $scorer -I -m pip --isolated install --require-hashes --only-binary=:all: `
    --index-url https://pypi.org/simple `
    --requirement benchmarks/scitech-paper3/windows-cp312-detached-score-requirements.txt
& $scorer -I -m pip --isolated check
```

Use appropriate paths to the three archives and a new output directory under an existing evaluator-only parent:

```powershell
& $scorer -I -B benchmarks/scitech-paper3/restore_detached_scores.py `
    --score-kit 'benchmarks/scitech-paper3/paper3-v18-score-source.zip' `
    --sealed-observations 'D:\review\observations\sealed-observations-and-decisions.private.zip' `
    --evaluator 'D:\review\evaluator\evaluator-only.private.zip' `
    --output 'D:\review\evaluator\v18-score-restore'
```

The launcher checks each archive SHA-256 before extraction, then runs the original scorers. A successful `verification.json` records 13 attempts, 3,566 archived packets and 13 byte-identical route-figure input files. The canonical score comparison excludes only the scorer process ID. The [Linux receiver](LINUX-RECEIVER.md) verifies the same scores and restores the original figure-file line endings only when they reproduce the submitted file hash.

Use the [Windows proposal receiver](WINDOWS-RECEIVER.md) to recompute positions from archived observations. Use the [fresh CUDA receipt](fresh-render-validation.json) for the independent check that starts from the native inputs and regenerates the observations.

## Verify the command-only controller belief

The original scorecard reports zero applied position updates as a configured study condition. Check the condition against the actual sealed belief and motion records with the audit below.

```powershell
& $scorer -I -B benchmarks/scitech-paper3/audit_command_belief.py `
    --detached-workspace 'D:\review\evaluator\v18-score-restore'
```

The audit verifies the score, trace, plan and public command-menu hashes. It reconstructs belief from the pinned starting pose and accepted fractions of each logged nominal command. Windows reproduced the exact binary64 values of all 3,099 recorded beliefs at reset and action boundaries across 13 drives, including 547 refused commands. This establishes the recorded position updates from motion alone. The replay holds the recorded actions and timing fixed, so it cannot estimate how changing frontend latency would affect a new drive. [Command-belief receipt](command-belief-validation.json).

Use Windows for this exact belief check. Ubuntu verified the separate detached score replay for all 13 drives. Its command-only audit diverged by at most 2.0 × 10⁻¹⁵ m in 153 boundaries on one drive, with identical headings. A high-precision trigonometry reference gave the same measured discrepancy on both operating systems. The strict verifier retains the original archived binary64 check. [Platform comparison](command-belief-platform-validation.json).
