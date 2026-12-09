"""Verify loose Paper 3 inputs or restore one pinned custody bundle."""

import argparse
import hashlib
import json
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import BadZipFile, ZipFile

ROLES = ("actor", "recordings", "evaluator")
INDEX = Path(__file__).with_name("reviewer-intake-pins.json")
CUSTODY = Path(__file__).with_name("reviewer-intake-validation.json")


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


def restore_custody(archive, destination, specs, pin):
    """Verify the complete transport before opening it, then stage exact members."""
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(f"Restore destination already exists: {destination}")
    expected = {spec["name"]: spec["bytes"] for spec in specs}
    with archive.open("rb") as source:
        size = source.seek(0, 2)
        if size != pin["bytes"]:
            raise ValueError(f"Custody ZIP size mismatch: expected {pin['bytes']}, found {size}")
        source.seek(0)
        digest = hashlib.file_digest(source, "sha256").hexdigest()
        if digest != pin["sha256"]:
            raise ValueError(f"Custody ZIP SHA-256 mismatch: expected {pin['sha256']}, found {digest}")
        source.seek(0)
        with ZipFile(source) as bundle:
            members = bundle.infolist()
            actual = {member.filename: member.file_size for member in members}
            if len(members) != len(expected) or actual != expected:
                raise ValueError("Custody ZIP member names or sizes do not match this role")
            with TemporaryDirectory(prefix=".paper3-restore-", dir=destination.parent) as temp:
                stage = Path(temp) / "verified"
                stage.mkdir()
                for member in members:
                    with (
                        bundle.open(member) as original,
                        (stage / member.filename).open("xb") as restored,
                    ):
                        shutil.copyfileobj(original, restored)
                checks = verify(specs, stage)
                if any(check["status"] != "verified" for check in checks):
                    raise ValueError("Restored member failed SHA-256 verification")
                if destination.exists() or destination.is_symlink():
                    raise FileExistsError(f"Restore destination already exists: {destination}")
                stage.rename(destination)
    return checks


def main():
    index = json.loads(INDEX.read_bytes())
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--role", choices=ROLES, required=True)
    input_mode = parser.add_mutually_exclusive_group(required=True)
    input_mode.add_argument("--downloads", type=Path)
    input_mode.add_argument("--custody-zip", type=Path)
    parser.add_argument("--restore-to", type=Path, help="New directory for the verified role files")
    parser.add_argument("--workflow", choices=("all", *index["workflows"]), default="all")
    args = parser.parse_args()
    if args.downloads is not None and not args.downloads.is_dir():
        parser.error("--downloads must be an existing directory for the selected role")
    if args.custody_zip is not None and (args.restore_to is None or args.workflow != "all"):
        parser.error("--custody-zip requires --restore-to and restores the entire role")
    if args.downloads is not None and args.restore_to is not None:
        parser.error("--restore-to requires --custody-zip")
    artifacts = [
        item
        for item in index["artifacts"]
        if item["role"] == args.role
        and (args.workflow == "all" or args.workflow in item["workflows"])
    ]
    if not artifacts:
        parser.error("The selected workflow has no input files for this role")
    if args.custody_zip is not None:
        custody = json.loads(CUSTODY.read_bytes())
        if custody["submitted_pdf_sha256"] != index["submitted_pdf_sha256"]:
            parser.exit(1, "Custody and loose-file pins name different submissions\n")
        pin = next(item for item in custody["paper_custody"] if item["role"] == args.role)
        try:
            checks = restore_custody(args.custody_zip, args.restore_to, artifacts, pin)
        except (OSError, ValueError, BadZipFile) as error:
            parser.exit(1, f"{error}\n")
    else:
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
    if args.custody_zip is not None:
        report["custody_archive_sha256"] = pin["sha256"]
        report["restored_to"] = str(args.restore_to)
    print(json.dumps(report, indent=2))
    return int(len(verified) != len(artifacts))


if __name__ == "__main__":
    raise SystemExit(main())
