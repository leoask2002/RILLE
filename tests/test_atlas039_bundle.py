"""Small authored controls for the Atlas bundle receiver."""

import json
import unittest
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile

from scripts.atlas039_bundle import canonical_member, verify_bundle


def describe(name, payload):
    return {"name": name, "bytes": len(payload), "sha256": sha256(payload).hexdigest()}


class AtlasBundleTest(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.name = "atlas039-frozen-01.zip"
        self.path = "reports/local/scene.usda"
        self.payload = b"#usda 1.0\n"
        self.member = describe(self.path, self.payload)
        self.member["path"] = self.member.pop("name")
        inventory = {
            "release_commit": "fixture",
            "freeze_manifest": self.member,
            "frozen_atlas": [{"planned_name": self.name, "members": [self.member]}],
            "additional_append_inputs": [],
        }
        raw = json.dumps(inventory).encode()
        self.inventory_hash = sha256(raw).hexdigest()
        (self.root / "Atlas-039-RC3-transfer-inventory.json").write_bytes(raw)
        self.receipt = {
            "inventory_sha256": self.inventory_hash,
            "source_release_commit": inventory["release_commit"],
            "freeze_manifest": self.member,
        }

    def package(self, path=None, payload=None, *, split=False):
        target = self.root / self.name
        with ZipFile(target, "w") as archive:
            archive.writestr(path or self.path, payload or self.payload)
        data = target.read_bytes()
        spec = describe(self.name, data)
        if split:
            target.unlink()
            spec["parts"] = []
            for idx, piece in enumerate((data[:37], data[37:]), start=1):
                volume = f"{self.name}.{idx:03}"
                (self.root / volume).write_bytes(piece)
                spec["parts"].append(describe(volume, piece))
        self.receipt["verified_archives"] = [spec]
        (self.root / "archive-receipt.json").write_text(json.dumps(self.receipt), encoding="utf-8")

    def test_split_round_trip(self):
        self.package(split=True)
        output = self.root / "receiver"
        count = verify_bundle(self.root, output, expected_inventory=self.inventory_hash)
        self.assertEqual(
            count, {"archives": 1, "files": 1, "uncompressed_bytes": len(self.payload)}
        )
        self.assertEqual((output / self.path).read_bytes(), self.payload)

    def test_runtime_only_does_not_require_the_rebuild_archive(self):
        self.package()
        inventory_path = self.root / "Atlas-039-RC3-transfer-inventory.json"
        inventory = json.loads(inventory_path.read_bytes())
        append_name = "atlas039-append-inputs-01.zip"
        member = describe("unused", b"parent-input")
        member["path"] = "rebuild/source.dat"
        inventory["additional_append_inputs"] = [{"planned_name": append_name, "members": [member]}]
        raw = json.dumps(inventory).encode()
        inventory_path.write_bytes(raw)
        expected = sha256(raw).hexdigest()
        self.receipt["inventory_sha256"] = expected
        self.receipt["verified_archives"].append(describe(append_name, b"absent archive"))
        (self.root / "archive-receipt.json").write_text(json.dumps(self.receipt), encoding="utf-8")

        result = verify_bundle(self.root, expected_inventory=expected, runtime_only=True)
        self.assertEqual(result["archives"], 1)
        with self.assertRaisesRegex(ValueError, "Incomplete archive volume roster"):
            verify_bundle(self.root, expected_inventory=expected)
        (self.root / self.name).unlink()
        with self.assertRaisesRegex(ValueError, self.name):
            verify_bundle(self.root, expected_inventory=expected, runtime_only=True)

    def test_corrupt_volume_leaves_no_output(self):
        self.package(split=True)
        (self.root / f"{self.name}.002").write_bytes(b"bad")
        output = self.root / "receiver"
        with self.assertRaisesRegex(ValueError, "end of file"):
            verify_bundle(self.root, output, expected_inventory=self.inventory_hash)
        self.assertFalse(output.exists())

    def test_rehashed_archive_cannot_change_frozen_member(self):
        self.package(payload=b"#usda 2.0\n")
        with self.assertRaisesRegex(ValueError, "SHA-256 differs"):
            verify_bundle(self.root, expected_inventory=self.inventory_hash)

    def test_refuses_unexpected_member(self):
        self.package(path="../scene.usda")
        with self.assertRaisesRegex(ValueError, "Unexpected or repeated ZIP paths"):
            verify_bundle(self.root, expected_inventory=self.inventory_hash)

    def test_windows_path_rules(self):
        for path in ("dir/../file", "dir\u005cfile", "C:/file", "dir/NUL.txt", "dir/file."):
            with self.subTest(path=path), self.assertRaises(ValueError):
                canonical_member(path)

    def test_original_freeze_controls_a_rehashed_transport_inventory(self):
        from scripts import atlas039_bundle

        original = b"original asset"
        changed = b"modified asset"
        self.assertEqual(len(original), len(changed))
        original_member = {"path": self.path, **describe(self.path, original)}
        original_member.pop("name")
        freeze = json.dumps(
            {"files": 1, "bytes": len(original), "assets": [original_member]}
        ).encode()
        freeze_member = {"path": atlas039_bundle.FREEZE_PATH, **describe("freeze", freeze)}
        freeze_member.pop("name")

        def stage_payload(payload):
            target = self.root / self.name
            with ZipFile(target, "w") as archive:
                archive.writestr(atlas039_bundle.FREEZE_PATH, freeze)
                archive.writestr(self.path, payload)
            transfer = {
                "release_commit": "fixture",
                "freeze_manifest": freeze_member,
                "frozen_atlas": [
                    {
                        "planned_name": self.name,
                        "members": [
                            freeze_member,
                            {
                                **original_member,
                                "sha256": sha256(payload).hexdigest(),
                            },
                        ],
                    }
                ],
                "additional_append_inputs": [],
            }
            raw = json.dumps(transfer).encode()
            (self.root / atlas039_bundle.TRANSFER_INDEX).write_bytes(raw)
            pin = sha256(raw).hexdigest()
            receipt = {
                "inventory_sha256": pin,
                "source_release_commit": "fixture",
                "freeze_manifest": freeze_member,
                "verified_archives": [describe(self.name, target.read_bytes())],
            }
            (self.root / atlas039_bundle.TRANSPORT_RECEIPT).write_text(json.dumps(receipt))
            return pin

        with (
            patch.object(atlas039_bundle, "FREEZE_SHA256", freeze_member["sha256"]),
            patch.object(atlas039_bundle, "FROZEN_FILES", 1),
            patch.object(atlas039_bundle, "FROZEN_BYTES", len(original)),
        ):
            pin = stage_payload(original)
            result = verify_bundle(self.root, expected_inventory=pin, exact_freeze=True)
            self.assertEqual(result["frozen_files"], 1)
            self.assertEqual(result["frozen_bytes"], len(original))
            output = self.root / "refused"
            pin = stage_payload(changed)
            with self.assertRaisesRegex(ValueError, "disagrees with the original freeze"):
                verify_bundle(self.root, output, expected_inventory=pin, exact_freeze=True)
            self.assertFalse(output.exists())


if __name__ == "__main__":
    unittest.main()
