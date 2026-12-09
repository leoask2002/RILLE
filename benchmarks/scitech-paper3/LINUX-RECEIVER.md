# Run the archived Paper 3 checks on Linux

Use a Linux x86-64 receiver with glibc and CPython 3.12. The [intake guide](REVIEWER-INTAKE.md) identifies the exact actor, recordings and evaluator inputs. Use separate actor and evaluator workspaces. For the fresh CUDA campaign, use the separately qualified [Windows closed-loop procedure](CLOSED-LOOP.md).

## Detached evaluator

Start from the public RILLE checkout. Set `recordings` and `truth` to the paths supplied separately to the evaluator. Use a new directory for the output.

```bash
package="$PWD/benchmarks/scitech-paper3"
python3.12 -m venv .paper3-linux-scorer
score_python="$PWD/.paper3-linux-scorer/bin/python"
"$score_python" -I -m pip --isolated install --only-binary=:all: --require-hashes \
    --requirement "$package/linux-cp312-detached-score-requirements.txt"
"$score_python" -I -B "$package/restore_detached_scores.py" \
    --score-kit "$package/paper3-v18-score-source.zip" \
    --sealed-observations "$recordings/sealed-observations-and-decisions.private.zip" \
    --evaluator "$truth/evaluator-only.private.zip" --output "$evaluator_output"
```

The original scorer produces JSON using platform line endings. The archived route-figure inputs use CRLF. The receiver restores CRLF only when the resulting file matches the exact submitted SHA-256, and records both hashes. Score values are separately checked against their original scientific digest. The scorer process identifier remains outside that digest.

An offline Ubuntu 24.04.5 guest with CPython 3.12.3 and NumPy 2.2.6 verified 3,566 packets across all 13 archived drives. The generated LF hashes matched the LF equivalents of all 13 archived CRLF figure files, and the final saved files matched every submitted figure-input hash. The unmodified scientific scorecard verifier passed every drive.

The separate [command-only belief audit](DETACHED-SCORE.md#verify-the-command-only-controller-belief) uses Windows for exact IEEE binary64 comparison. The strict Ubuntu audit rejected a position difference on one drive. An offline follow-up measured a maximum planar discrepancy of 2.0 × 10⁻¹⁵ m across the 3,099 beliefs. The detached scores and restored figure-file hashes still matched on Ubuntu. [Platform comparison](command-belief-platform-validation.json).

Run the recorded arithmetic comparison on a completed detached restore with:

```bash
"$score_python" -I -B "$package/diagnose_command_belief_math.py" \
    --detached-workspace "$evaluator_output"
```

## Proposal inference diagnostic

Use the [Windows proposal replay](WINDOWS-RECEIVER.md) to verify all 494 proposals against the archive. The Ubuntu CPU diagnostic used the original proposal source and the exact actor-only inputs for `launch-002`, with Torch 2.7.0+cpu. It reproduced all 20 packet identities, A48 support values, depth-pixel counts, and Censible positions. The CNN-B proposal coordinates differed on all 20 queries, with a maximum 2D difference of 1.573 µm. The exact verifier returned exit 1 and left the proposal JSONL for diagnosis. The [validation receipt](linux-receiver-validation.json) records the output hashes and the scope of the comparison.

To repeat this diagnostic, set `actor_downloads` to the directory containing the actor archives and set `actor_source` and `actor_output` to fresh paths. Keep evaluator data in the detached workspace. The copied interpreter preserves the virtual environment when the archived launcher resolves the runtime path.

```bash
package="$PWD/benchmarks/scitech-paper3"
python3.12 -m venv --copies .paper3-linux-actor
actor_python="$PWD/.paper3-linux-actor/bin/python"
"$actor_python" -I -m pip --isolated install --only-binary=:all: --require-hashes \
    --requirement "$package/linux-cp312-proposal-requirements.txt"
"$actor_python" -I -m zipfile -e "$package/paper3-v18-proposal-source.zip" "$actor_source"
MKL_NUM_THREADS=1 "$actor_python" -EsB "$actor_source/run_handoff.py" \
    "$actor_downloads" "$actor_output" --runtime "$actor_python" --attempt launch-002
```
