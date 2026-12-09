"""Restore and verify Paper 3 V18 scores inside a detached evaluator workspace."""

import argparse
from contextlib import ExitStack
from hashlib import file_digest, sha256
from importlib.metadata import version
import json
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile


SCORE_KIT_SHA256 = {
    "373c0ba66c0b305b3ea9ba13e8502834019997ef503f585f21a3c7690e256d71",
    "1fbdec6c1790804491aa5b80b50fcdac16bb83b1c2b7f9e13b1b94a4deb5b3c1",
    "9f1cdbc71501526f845f17d7bbecf928c6b7ccaa154095017be85b25cf1d62a1",
}
OBSERVATION_SHA256 = {"272b8ca0d4db21332310a2fab78bc662a2e8df0859d34ccef07d1051c134001d"}
EVALUATOR_SHA256 = {"4cfd34ec66470a5ec640f6f8a1cb53e9fe5dabcbfedede4cd384dca33181f85c"}


def read_json(path):
    return json.loads(path.read_bytes())


def open_frozen_archive(stack, path, allowed, role):
    stream = stack.enter_context(path.open("rb"))
    digest = file_digest(stream, "sha256").hexdigest()
    if digest not in allowed:
        raise SystemExit(f"{role} archive SHA-256 mismatch: {digest}")
    stream.seek(0)
    return stack.enter_context(ZipFile(stream)), digest


def verify_attempt(workspace, spec):
    attempt = workspace / spec["attempt"]
    runner = workspace / spec["runner"]
    subprocess.run(
        [sys.executable, "-E", "-s", "-B", str(runner), str(attempt)],
        check=True,
        cwd=workspace,
        stdout=subprocess.DEVNULL,
    )

    score = read_json(attempt / "scorecard.json")
    del score["scorer_pid"]
    canonical = json.dumps(score, sort_keys=True, separators=(",", ":")).encode()
    if sha256(canonical).hexdigest() != spec["score_values_sha256"]:
        raise SystemExit(f"Frozen score values disagree for {spec['attempt']}")
    figure = attempt / "route-figure-data.json"
    if sha256(figure.read_bytes()).hexdigest() != spec["figure_inputs_sha256"]:
        raise SystemExit(f"Frozen figure inputs disagree for {spec['attempt']}")
    if score["delivered_packets"] != spec["observation_count"]:
        raise SystemExit(f"Frozen observation count disagrees for {spec['attempt']}")
    return score["delivered_packets"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--score-kit", type=Path, required=True)
    parser.add_argument("--sealed-observations", type=Path, required=True)
    parser.add_argument("--evaluator", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True, help="new evaluator-only directory")
    args = parser.parse_args()

    if sys.version_info[:2] != (3, 12):
        parser.exit(2, "Use Python 3.12 with NumPy 2.2.6.\n")
    if version("numpy") != "2.2.6":
        parser.exit(2, "Use Python 3.12 with NumPy 2.2.6.\n")

    workspace = args.output.resolve()
    if workspace.exists():
        parser.exit(2, "Choose a new evaluator-only output directory.\n")
    with ExitStack() as stack:
        runner, runner_sha = open_frozen_archive(stack, args.score_kit, SCORE_KIT_SHA256, "Score kit")
        packets, packets_sha = open_frozen_archive(
            stack, args.sealed_observations, OBSERVATION_SHA256, "Sealed observations"
        )
        evaluator, evaluator_sha = open_frozen_archive(
            stack, args.evaluator, EVALUATOR_SHA256, "Evaluator"
        )
        workspace.mkdir(parents=False, exist_ok=False)
        # Only the hash-pinned archives enter this workspace. No actor is launched.
        for archive in (runner, packets, evaluator):
            archive.extractall(workspace)

    spec = read_json(workspace / "expected.json")
    count = 0
    for run in spec["runs"]:
        count += verify_attempt(workspace, run)
        print(f"{run['attempt']}: archived score and figure inputs match.", flush=True)

    receipt = {
        "submitted_pdf_sha256": spec["submitted_pdf_sha256"],
        "archive_sha256": {
            "score_kit": runner_sha,
            "sealed_observations_and_decisions": packets_sha,
            "evaluator_only": evaluator_sha,
        },
        "python": ".".join(map(str, sys.version_info[:3])),
        "numpy": "2.2.6",
        "verified_attempts": len(spec["runs"]),
        "archived_packets": count,
        "score_values_match_except": ["scorer_pid"],
        "figure_input_files_byte_exact": len(spec["runs"]),
    }
    with (workspace / "verification.json").open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(receipt, stream, indent=2)
        stream.write("\n")
    print(f"Verified {count:,} archived packets across {len(spec['runs'])} attempts.")


if __name__ == "__main__":
    main()
