# Get and verify the exact reviewer inputs

Start at the public RILLE URL printed in the submitted PDF. Its [reviewer guide](README.md) leads to the open source and scalar checks. The [submission evidence index](EVIDENCE.md) connects each figure and table to its verification commands.

## Request the files for your role

The [exact input manifest](reviewer-intake-pins.json) records original filenames, byte counts, SHA-256 hashes and the workflows each file supports. The custodian can supply checked files individually or use one of these custody bundles through the submission's approved controlled channel. Keep the three roles in separate workspaces. The actor receives the maps, weights and proposal or controller observations it uses. The detached evaluator receives the sealed output and its own reference inputs after the actor exits.

| Role | Custody bundle | Verified archive SHA-256 |
| --- | --- | --- |
| Actor | `SciTech-Paper3-v18-actor-custody.private.zip`, 18 files | `875edd9545f8a054b6908700e36f8ed6d42e09385f55a0f5f0eddd4518b7d7e2` |
| Archived recordings | `SciTech-Paper3-v18-recordings-custody.private.zip`, 1 file | `36625c481c2ac7390476b97821b6017ac1c68e668686df74bb9f0831b162aac2` |
| Detached evaluator | `SciTech-Paper3-v18-evaluator-custody.private.zip`, 6 files | `9ef1c15e9e47290c2e9b52081bc0db11516f06bb07db59a149d6220d361db76b` |

The [controlled Paper 3 handoff](https://app.notion.com/43026b72ec87808c8d20e0a7e5a79b63) lists the existing project copies. The custody bundle hashes identify the prepared transports. Access for an independent reviewer requires confirmation by the custodian. The two raw LROC rasters and the recipe for rebuilding the exact three orbital transfer ZIPs can be obtained via the [public orbital rebuild](REBUILD-ORBITAL.md).

## Verify a clean intake

For a custody bundle, use its single-step verification and restore. Run the command from the public source checkout. The parent of the destination directory must exist, and the role directory itself must be new. The command checks the outer SHA-256 before opening the ZIP, verifies every file against the exact input manifest, and places only that role's still-packed inputs in the destination.

```powershell
py -3.12 -I -B benchmarks/scitech-paper3/verify_reviewer_intake.py `
  --role actor --custody-zip 'D:\transfer\SciTech-Paper3-v18-actor-custody.private.zip' `
  --restore-to 'D:\review\actor-downloads'
```

Use `--role recordings` and `--role evaluator` with their own archives and destination directories. The verifier refuses a wrong role, an altered archive or a pre-existing destination. It leaves nested inputs packed for the workflow-specific readers.

The [Windows restore receipt](custody-restore-validation.json) verifies all 25 original files from the three pinned custody bundles. It also records rejection of a same-size altered archive, a wrong role, an existing destination and an invalid member.

For individual transfers, retain the exact filenames and run the existing directory check. Python 3.11 or later is sufficient for either intake mode.

```powershell
py -3.12 -I -B benchmarks/scitech-paper3/verify_reviewer_intake.py `
  --role actor --downloads 'D:\review\actor-downloads' --workflow proposal-replay
```

Use `--role recordings` or `--role evaluator` in the respective workspace, replacing `--downloads` with that workspace's directory. Omit `--workflow` to check every file in that role. Exit 0 means all requested files matched. Exit 1 lists any missing file or byte mismatch in the JSON output. The workflow-specific launchers still check their internal role and scientific pins. A clean custody extraction reproduced the 494 archived paired queries. The independent scorer verified 3,566 packets and all 13 archived attempt scores and figure inputs, with the scorer process identifier outside the scientific comparison.

| Workload | Workflow flag | Run instructions |
| --- | --- | --- |
| Fresh 200 m closed-loop render and detached scoring | `closed-loop` | [Fresh campaign](CLOSED-LOOP.md) |
| Inference on the original 200 m archived queries | `proposal-replay` | [Windows actor receiver](WINDOWS-RECEIVER.md) |
| Detached re-score of the 13 archived 200 m drives | `archived-200m-score` | [Windows detached scorer](DETACHED-SCORE.md) or [Linux detached scorer](LINUX-RECEIVER.md) |
| Four-route matching and paid sensing | `supporting-controls` | [Supporting replay](SUPPORTING-REPLAY.md) |
| Fresh short-route checkpoint rollouts | `short-route` | [Short-route actor and score](SHORT-ROUTE-INFERENCE.md) |
| Native shadow forecasts | `native-shadow` | [Native inference replay](NATIVE-SHADOW-INFERENCE.md) |
| Archived short-route and native Table 9 scores | `archived-short-native` | [Archive-only controls](SHORT-NATIVE-CONTROLS.md) |
| Both Apollo held experiments | `apollo-held` | [Held controls and actor replays](HELD-CONTROLS.md) |
| Controlled Figure 10 plate | `figure-10` | [Figure regeneration](FIGURE-REPRODUCTION.md) |

## Verify the full Atlas and its rebuild inputs

Obtain the archive inventory, receipt, seven frozen ZIPs and the optional eighth rebuild-input ZIP from the [controlled Atlas handoff](https://app.notion.com/p/42b26b72ec878057b1b7f6b9063da871#42c26b72ec8780f08d04d5b29365cef7). Keep numbered parts under their original names if the transport uses split files. Check the full native map and historical rebuild inputs with the existing [Atlas verifier](../../docs/atlas039-reproduction.md).

```powershell
py -3.12 scripts/atlas039_bundle.py --downloads 'D:\review\atlas-downloads' --exact-freeze
```

The [local transfer audit](reviewer-intake-validation.json) verified all eight archives from the original 23 local split parts. The 6,838 archive members include the 4,089-file frozen map and its separate source lineage. For the runtime map alone, add `--runtime-only`. Use the native scene guide to install it or the [route mesh recipe](REBUILD-ROUTE-MESH.md) to regenerate the separately pinned 200 m plant cache. Download verification is separate from native simulator execution and independent access.
