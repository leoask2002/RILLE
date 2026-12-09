# Reproduce the four-route and paid-sensing controls

This replay covers the four-route comparator in Tables 1 and 6 and Fig. 8, and the paid-sensing result in Table 1 and Fig. 9. It reruns the frozen CPU inference against delivered simulator observations, seals the results, then runs the original detached scorers. For Table 9 and the separate held-scan panel in Fig. 9, use the [supporting-count audit](audit_supporting.py).

## Required inputs

Use the [pinned Windows receiver environment](WINDOWS-RECEIVER.md) and restore the [closed-loop source stage](CLOSED-LOOP.md) with the authorized frozen model and orbital inputs. Stop after `prepare`. The supporting replay uses its pinned code, map, route configuration and calibration.

| Intake file | Intended recipient |
| --- | --- |
| `SciTech-Paper3-v18-four-route-observations.private.zip` | Actor custodian. Original four-route inputs and the eight-view station fixture. |
| `SciTech-Paper3-v18-paid-sense-observations.private.zip` | Actor custodian. Complete 20-assignment paid FIT deck. |
| `SciTech-Paper3-v18-supporting-evaluator-only.private.zip` | Detached evaluator only. Four transition journals, matching initial records and the paid FIT reference. |

Request the restricted archives through the approved submission channel, using the [controlled project handoff](https://app.notion.com/43026b72ec87808c8d20e0a7e5a79b63). The [public source kit](paper3-v18-supporting-source.zip) includes the launchers, code and original scientific-output hashes. Keep the submission data and evaluator archive in separately authorized locations.

## Seal actor predictions

```powershell
$source = 'D:\review\supporting-source'
Expand-Archive -LiteralPath 'benchmarks/scitech-paper3/paper3-v18-supporting-source.zip' -DestinationPath $source
$intake = 'D:\review\supporting-intake'
& $receiverPython -I -B "$source/run_supporting.py" prepare `
  --stage 'D:\review\v18-closed-loop-stage' `
  --downloads 'D:\review\actor-downloads' --output $intake
& $receiverPython -I -B "$source/run_supporting.py" infer --actor "$intake/actor"
```

Preparation verifies the original terminal digest and supplies a hash token to the actor. It retains the station packet roster and removes the previously scored station summaries. The relocated actor is staged without the evaluator journals or plant terrain. Each inference process runs with CUDA hidden. An audit hook rejects reads from the transfer staging folder or protected evaluator paths.

## Score the sealed outputs

```powershell
& $receiverPython -I -B "$source/run_supporting.py" score --actor "$intake/actor" `
  --archive 'D:\review\evaluator-downloads\SciTech-Paper3-v18-supporting-evaluator-only.private.zip' `
  --output 'D:\review\supporting-score'
```

The score step checks the prediction seals before restoring the evaluator inputs into its own directory. The receipts verify 26 four-route prediction files per variant, 23 distinct media hashes, 20 paid assignments, and 16 paid assignments with paired support. The paid stop charged 10.5 simulated seconds in the original fixture and yielded mean raw errors of 4.494 m for CNN-B and 37.512 m for the local Censible-style reconstruction on the paired subset. There were zero active fixes. These are archived simulator controls in the stated setting. Use the [supporting evidence receipt](supporting-replay-validation.json) for the original statistical scope. CPU durations and process IDs vary between executions.
