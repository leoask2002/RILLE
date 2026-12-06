"""Verify and optionally unpack the access-controlled Atlas-039 RC3 bundle."""

import argparse
import json
import re
from hashlib import sha256
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory
from urllib.parse import quote, urlsplit
from urllib.request import urlopen
from zipfile import BadZipFile, ZipFile

INVENTORY_SHA256 = "8bb070489f4d3ffef969cb83533f61c8c279d4cdcc9430f6aa749e570cc0f4b2"
FREEZE_PATH = "reports/local/ce4-release/atlas039-freeze-001/atlas039-freeze.json"
FREEZE_SHA256 = "ea5ebf10d0eb274394450b0c1d3cdd2d11b03b1bb9665e3528753c7f8a2646f8"
FROZEN_FILES = 4089
FROZEN_BYTES = 12892923065
TRANSFER_INDEX = "Atlas-039-RC3-transfer-inventory.json"
TRANSPORT_RECEIPT = "archive-receipt.json"
CHUNK = 4 * 1024 * 1024
WINDOWS_RESERVED = {
    "con",
    "prn",
    "aux",
    "nul",
    *(f"{p}{i}" for p in ("com", "lpt") for i in range(1, 10)),
}


def canonical_member(name):
    path = PurePosixPath(name)
    if not path.parts or path.is_absolute() or path.as_posix() != name:
        raise ValueError(f"Invalid relative path: {name}")
    for part in path.parts:
        if not re.fullmatch(r"[A-Za-z0-9_.-]+", part) or part.endswith("."):
            raise ValueError(f"Invalid path component: {name}")
        if part.split(".")[0].casefold() in WINDOWS_RESERVED:
            raise ValueError(f"Reserved filename: {name}")
    return path


def copy_checked(source, spec, target=None, combined=None):
    digest = sha256()
    expected = spec["bytes"]
    remaining = expected
    if type(expected) is not int or expected < 0:
        raise ValueError("Invalid expected size")
    while remaining:
        data = source.read(min(remaining, CHUNK))
        if not data:
            raise ValueError("Unexpected end of file")
        remaining -= len(data)
        digest.update(data)
        if combined is not None:
            combined.update(data)
        if target is not None:
            target.write(data)
    if source.read(1) or digest.hexdigest() != spec["sha256"]:
        raise ValueError("Size or SHA-256 differs")


def read_bundle(downloads, expected_inventory, *, runtime_only=False):
    path = downloads / TRANSFER_INDEX
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != expected_inventory:
        raise ValueError("Inventory SHA-256 differs")
    inventory = json.loads(raw)
    receipt = json.loads((downloads / TRANSPORT_RECEIPT).read_bytes())
    if (
        receipt["inventory_sha256"] != expected_inventory
        or receipt["source_release_commit"] != inventory["release_commit"]
        or receipt["freeze_manifest"] != inventory["freeze_manifest"]
    ):
        raise ValueError("Archive receipt describes a different dataset")
    archive_specs = receipt["verified_archives"]
    groups = inventory["frozen_atlas"] + inventory["additional_append_inputs"]
    if [spec["name"] for spec in archive_specs] != [group["planned_name"] for group in groups]:
        raise ValueError("Archive roster differs from the inventory")
    seen = set()
    for group in groups:
        if len(canonical_member(group["planned_name"]).parts) != 1:
            raise ValueError("Archive names must be filenames")
        for member in group["members"]:
            name = canonical_member(member["path"]).as_posix().casefold()
            if name in seen:
                raise ValueError(f"Repeated member path: {name}")
            seen.add(name)
    pairs = list(zip(groups, archive_specs, strict=True))
    return pairs[: len(inventory["frozen_atlas"])] if runtime_only else pairs


def verified_archive(downloads, scratch, spec):
    name = spec["name"]
    existing = downloads / name
    if existing.is_file():
        with existing.open("rb") as source:
            copy_checked(source, spec)
        return existing

    parts = spec.get("parts", [])
    if not parts or sum(part["bytes"] for part in parts) != spec["bytes"]:
        raise ValueError("Incomplete archive volume roster")
    rebuilt = scratch / name
    digest = sha256()
    with rebuilt.open("xb") as output:
        for idx, part in enumerate(parts, start=1):
            if part["name"] != f"{name}.{idx:03}":
                raise ValueError("Unexpected archive volume name or order")
            with (downloads / part["name"]).open("rb") as source:
                copy_checked(source, part, output, digest)
    if digest.hexdigest() != spec["sha256"]:
        raise ValueError("Reassembled archive SHA-256 differs")
    return rebuilt


def check_frozen_members(data, groups):
    if sha256(data).hexdigest() != FREEZE_SHA256:
        raise ValueError("Original Atlas-039 freeze manifest SHA-256 differs")
    freeze = json.loads(data)
    frozen = {item["path"]: item for item in freeze["assets"]}
    if (
        len(frozen) != FROZEN_FILES
        or len(freeze["assets"]) != FROZEN_FILES
        or freeze["files"] != FROZEN_FILES
        or freeze["bytes"] != FROZEN_BYTES
        or sum(item["bytes"] for item in frozen.values()) != FROZEN_BYTES
    ):
        raise ValueError("Original Atlas-039 freeze manifest inventory differs")
    staged = {spec["path"]: spec for group, _ in groups for spec in group["members"]}
    for path, original in frozen.items():
        item = staged.get(path)
        if item is None or (item["bytes"], item["sha256"]) != (
            original["bytes"],
            original["sha256"],
        ):
            raise ValueError(f"Transfer inventory disagrees with the original freeze: {path}")


def verify_bundle(
    downloads,
    output=None,
    *,
    expected_inventory=INVENTORY_SHA256,
    runtime_only=False,
    exact_freeze=False,
):
    groups = read_bundle(downloads, expected_inventory, runtime_only=runtime_only)
    if output is not None and output.exists():
        raise ValueError(f"Choose a new output directory: {output}")
    parent = output.parent.resolve(strict=True) if output is not None else None
    counts = {"archives": 0, "files": 0, "uncompressed_bytes": 0}
    freeze_checked = False
    with TemporaryDirectory(prefix="rille-atlas039-", dir=parent) as tmp:
        scratch = Path(tmp)
        extracted = scratch / "verified"
        if output is not None:
            extracted.mkdir()
        for group, spec in groups:
            name = spec["name"]
            try:
                archive_path = verified_archive(downloads, scratch, spec)
                with ZipFile(archive_path) as archive:
                    members = {member["path"]: member for member in group["members"]}
                    if (
                        len(archive.infolist()) != len(members)
                        or set(archive.namelist()) != members.keys()
                    ):
                        raise ValueError("Unexpected or repeated ZIP paths")
                    for entry in archive.infolist():
                        member = members[entry.filename]
                        if entry.is_dir() or entry.file_size != member["bytes"]:
                            raise ValueError(f"Unexpected member size or type: {entry.filename}")
                        if exact_freeze and entry.filename == FREEZE_PATH:
                            if member["sha256"] != FREEZE_SHA256 or entry.file_size > 4 * CHUNK:
                                raise ValueError(
                                    "Transfer omits the pinned original freeze manifest"
                                )
                            check_frozen_members(archive.read(entry), groups)
                            freeze_checked = True
                        with archive.open(entry) as source:
                            if output is None:
                                copy_checked(source, member)
                            else:
                                path = extracted.joinpath(*canonical_member(entry.filename).parts)
                                path.parent.mkdir(parents=True, exist_ok=True)
                                with path.open("xb") as target:
                                    copy_checked(source, member, target)
                        counts["files"] += 1
                        counts["uncompressed_bytes"] += member["bytes"]
                counts["archives"] += 1
                if archive_path.parent == scratch:
                    archive_path.unlink()
            except (BadZipFile, OSError, ValueError) as exc:
                raise ValueError(f"{name}: {exc}") from exc
        if exact_freeze:
            if not freeze_checked:
                raise ValueError("Transfer omits the pinned original freeze manifest")
            counts["frozen_files"] = FROZEN_FILES
            counts["frozen_bytes"] = FROZEN_BYTES
        if output is not None:
            if output.exists():
                raise ValueError(f"Output path became occupied: {output}")
            extracted.rename(output)
    return counts


def download_file(base, directory, name, spec=None, limit=8 * CHUNK):
    if len(canonical_member(name).parts) != 1:
        raise ValueError(f"Download name must be a filename: {name}")
    target = directory / name
    if target.exists():
        return
    with TemporaryDirectory(prefix="rille-transfer-", dir=directory) as temp:
        partial = Path(temp) / name
        url = base.rstrip("/") + "/" + quote(name)
        with urlopen(url, timeout=90) as source, partial.open("xb") as out:
            if urlsplit(source.geturl()).scheme != "https":
                raise ValueError("Atlas downloads require HTTPS")
            if spec is None:
                data = source.read(limit + 1)
                if len(data) > limit:
                    raise ValueError(f"Metadata download exceeds its verification budget: {name}")
                out.write(data)
            else:
                copy_checked(source, spec, out)
        partial.rename(target)


def download_bundle(base, directory, expected_inventory, runtime_only):
    url = urlsplit(base)
    if (
        url.scheme != "https"
        or not url.hostname
        or url.username
        or url.password
        or url.query
        or url.fragment
    ):
        raise ValueError("Use a public HTTPS release asset base URL")
    directory.mkdir(parents=True, exist_ok=True)
    download_file(base, directory, TRANSFER_INDEX)
    if sha256((directory / TRANSFER_INDEX).read_bytes()).hexdigest() != expected_inventory:
        raise ValueError("Inventory SHA-256 differs")
    download_file(base, directory, TRANSPORT_RECEIPT)
    for _, spec in read_bundle(directory, expected_inventory, runtime_only=runtime_only):
        if spec.get("parts") and not (directory / spec["name"]).exists():
            for i, part in enumerate(spec["parts"], start=1):
                if part["name"] != f"{spec['name']}.{i:03}":
                    raise ValueError("Unexpected archive volume name or order")
                download_file(base, directory, part["name"], part)
        else:
            download_file(base, directory, spec["name"], spec)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--downloads",
        type=Path,
        required=True,
        help="Folder containing the shared inventory, receipt and ZIPs or numbered pieces",
    )
    parser.add_argument(
        "--output", type=Path, help="Extract to this new directory. Omit to verify only."
    )
    parser.add_argument("--download-base", help="Public HTTPS base URL for the release assets")
    parser.add_argument(
        "--inventory-sha256",
        default=INVENTORY_SHA256,
        help="Transfer inventory digest published with the release",
    )
    parser.add_argument(
        "--exact-freeze",
        action="store_true",
        help="Verify the original 4,089-file freeze manifest and every listed asset",
    )
    parser.add_argument(
        "--runtime-only",
        action="store_true",
        help="Check and extract the frozen atlas. The separate Atlas-038 rebuild inputs are optional.",
    )
    args = parser.parse_args()
    try:
        if not re.fullmatch(r"[0-9a-f]{64}", args.inventory_sha256):
            raise ValueError("Expected a lowercase SHA-256 inventory pin")
        if args.download_base:
            download_bundle(
                args.download_base, args.downloads, args.inventory_sha256, args.runtime_only
            )
        result = verify_bundle(
            args.downloads.resolve(strict=True),
            args.output,
            expected_inventory=args.inventory_sha256,
            runtime_only=args.runtime_only,
            exact_freeze=args.exact_freeze or bool(args.download_base),
        )
    except (KeyError, OSError, ValueError) as exc:
        parser.exit(2, f"Atlas bundle refused: {exc}\n")
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
