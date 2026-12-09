"""Verify one role's authorized Paper 3 input files without extracting them."""

import argparse
import hashlib
import json
from pathlib import Path

ROLES = ("actor", "recordings", "evaluator")
INDEX = Path(__file__).with_name("reviewer-intake-pins.json")


def verify(specs, directory):
    checks = []
    for spec in specs:
        path = directory / spec["name"]
        check = {"name": spec["name"]}
        try:
            if not path.is_file():
                check["status"] = "missing"
            else:
                check["bytes"] = path.stat().st_size
                if check["bytes"] != spec["bytes"]:
                    check["status"] = "wrong_size"
                else:
                    with path.open("rb") as stream:
                        check["sha256"] = hashlib.file_digest(stream, "sha256").hexdigest()
                    check["status"] = (
                        "verified" if check["sha256"] == spec["sha256"] else "wrong_digest"
                    )
        except OSError:
            check["status"] = "unreadable"
        checks.append(check)
    return checks


def main():
    index = json.loads(INDEX.read_bytes())
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--role", choices=ROLES, required=True)
    parser.add_argument("--downloads", type=Path, required=True)
    parser.add_argument("--workflow", choices=("all", *index["workflows"]), default="all")
    args = parser.parse_args()
    if not args.downloads.is_dir():
        parser.error("--downloads must be an existing directory for the selected role")
    artifacts = [
        item
        for item in index["artifacts"]
        if item["role"] == args.role
        and (args.workflow == "all" or args.workflow in item["workflows"])
    ]
    if not artifacts:
        parser.error("The selected workflow has no input files for this role")
    checks = verify(artifacts, args.downloads)
    verified = [item for item in checks if item["status"] == "verified"]
    report = {
        "schema": "rille.scitech-paper3.intake-check/1",
        "role": args.role,
        "workflow": args.workflow,
        "submitted_pdf_sha256": index["submitted_pdf_sha256"],
        "required_files": len(artifacts),
        "verified_files": len(verified),
        "verified_bytes": sum(item["bytes"] for item in verified),
        "files": checks,
    }
    print(json.dumps(report, indent=2))
    return int(len(verified) != len(artifacts))


if __name__ == "__main__":
    raise SystemExit(main())
